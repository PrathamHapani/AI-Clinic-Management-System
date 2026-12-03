from __future__ import annotations

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.accounts.services import client_ip
from apps.appointments.models import (
    ACTIVE_SLOT_STATUSES,
    Appointment,
    AppointmentStatus,
    AppointmentStatusHistory,
    DoctorDayToken,
)
from apps.appointments.selectors import get_appointment
from apps.audit.services import log_event
from apps.clinics.models import Role
from apps.core.db import set_clinic_context
from apps.doctors.models import DoctorProfile
from apps.notifications.services import queue_appointment_reminder
from apps.patients.models import Patient

LEGAL_TRANSITIONS = {
    AppointmentStatus.SCHEDULED: {
        AppointmentStatus.CHECKED_IN,
        AppointmentStatus.CANCELLED,
        AppointmentStatus.NO_SHOW,
    },
    AppointmentStatus.CHECKED_IN: {
        AppointmentStatus.IN_CONSULTATION,
        AppointmentStatus.CANCELLED,
        AppointmentStatus.NO_SHOW,
    },
    AppointmentStatus.IN_CONSULTATION: {
        AppointmentStatus.COMPLETED,
        AppointmentStatus.CANCELLED,
    },
    AppointmentStatus.COMPLETED: set(),
    AppointmentStatus.CANCELLED: set(),
    AppointmentStatus.NO_SHOW: set(),
}


class AppointmentError(Exception):
    pass


def _clinic_day(clinic, when: datetime) -> date:
    tz = ZoneInfo(clinic.timezone or "Asia/Kolkata")
    return when.astimezone(tz).date()


def _next_token(*, clinic, doctor, day: date, actor) -> int:
    row, _ = DoctorDayToken.objects.select_for_update().get_or_create(
        clinic=clinic,
        doctor=doctor,
        day=day,
        defaults={"last_token": 0, "created_by": actor},
    )
    row.last_token += 1
    row.save(update_fields=["last_token", "updated_at"])
    return row.last_token


def _record_history(*, appointment, from_status, to_status, actor, note=""):
    AppointmentStatusHistory.objects.create(
        clinic=appointment.clinic,
        appointment=appointment,
        from_status=from_status or "",
        to_status=to_status,
        changed_by=actor,
        note=note,
    )


def _can_overbook(actor, clinic_roles) -> bool:
    if Role.CLINIC_ADMIN in (clinic_roles or ()):
        return True
    if Role.DOCTOR in (clinic_roles or ()):
        return True
    return False


@transaction.atomic
def book_appointment(
    *,
    clinic,
    actor,
    patient: Patient,
    doctor: DoctorProfile,
    starts_at: datetime,
    ends_at: datetime,
    reason: str = "",
    notes: str = "",
    is_overbook: bool = False,
    clinic_roles=None,
    request=None,
) -> Appointment:
    set_clinic_context(clinic.id)
    if patient.clinic_id != clinic.id or doctor.clinic_id != clinic.id:
        raise AppointmentError("Patient and doctor must belong to this clinic.")
    if ends_at <= starts_at:
        raise AppointmentError("ends_at must be after starts_at.")
    if is_overbook and not _can_overbook(actor, clinic_roles):
        raise AppointmentError("Only clinic admin or doctor may overbook.")

    day = _clinic_day(clinic, starts_at)
    token = _next_token(clinic=clinic, doctor=doctor, day=day, actor=actor)
    try:
        appt = Appointment.objects.create(
            clinic=clinic,
            created_by=actor,
            patient=patient,
            doctor=doctor,
            starts_at=starts_at,
            ends_at=ends_at,
            status=AppointmentStatus.SCHEDULED,
            token_no=token,
            is_overbook=is_overbook,
            reason=reason,
            notes=notes,
        )
    except IntegrityError as exc:
        raise AppointmentError("Time slot overlaps an existing appointment.") from exc

    _record_history(
        appointment=appt,
        from_status="",
        to_status=AppointmentStatus.SCHEDULED,
        actor=actor,
        note="booked",
    )
    log_event(
        action="appointment.create",
        actor=actor,
        clinic=clinic,
        entity_type="appointment",
        entity_id=str(appt.id),
        ip=client_ip(request) if request else None,
        metadata={"token_no": token, "is_overbook": is_overbook},
    )
    appt_id = str(appt.id)
    clinic_id = str(clinic.id)
    patient_ref = str(patient.id)
    transaction.on_commit(
        lambda: queue_appointment_reminder(
            appointment_id=appt_id,
            clinic_id=clinic_id,
            patient_ref=patient_ref,
        )
    )
    return appt


@transaction.atomic
def transition_appointment(
    *,
    clinic,
    actor,
    appointment_id,
    to_status: str,
    note: str = "",
    request=None,
) -> Appointment:
    set_clinic_context(clinic.id)
    appt = (
        Appointment.objects.select_for_update()
        .filter(clinic=clinic, id=appointment_id)
        .first()
    )
    if appt is None:
        raise Appointment.DoesNotExist("Appointment not found.")
    allowed = LEGAL_TRANSITIONS.get(appt.status, set())
    if to_status not in allowed:
        raise AppointmentError(f"Cannot move from {appt.status} to {to_status}.")
    previous = appt.status
    appt.status = to_status
    appt.save(update_fields=["status", "updated_at"])
    _record_history(
        appointment=appt,
        from_status=previous,
        to_status=to_status,
        actor=actor,
        note=note,
    )
    log_event(
        action="appointment.status_change",
        actor=actor,
        clinic=clinic,
        entity_type="appointment",
        entity_id=str(appt.id),
        ip=client_ip(request) if request else None,
        metadata={"from": previous, "to": to_status},
    )
    return appt


@transaction.atomic
def reschedule_appointment(
    *,
    clinic,
    actor,
    appointment_id,
    starts_at: datetime,
    ends_at: datetime,
    request=None,
) -> Appointment:
    set_clinic_context(clinic.id)
    appt = (
        Appointment.objects.select_for_update()
        .filter(clinic=clinic, id=appointment_id)
        .first()
    )
    if appt is None:
        raise Appointment.DoesNotExist("Appointment not found.")
    if appt.status not in {
        AppointmentStatus.SCHEDULED,
        AppointmentStatus.CHECKED_IN,
    }:
        raise AppointmentError("Only scheduled/checked-in appointments can be rescheduled.")
    if ends_at <= starts_at:
        raise AppointmentError("ends_at must be after starts_at.")
    old_start = appt.starts_at
    appt.starts_at = starts_at
    appt.ends_at = ends_at
    day = _clinic_day(clinic, starts_at)
    appt.token_no = _next_token(
        clinic=clinic, doctor=appt.doctor, day=day, actor=actor
    )
    try:
        appt.save(
            update_fields=["starts_at", "ends_at", "token_no", "updated_at"]
        )
    except IntegrityError as exc:
        raise AppointmentError("Time slot overlaps an existing appointment.") from exc
    _record_history(
        appointment=appt,
        from_status=appt.status,
        to_status=appt.status,
        actor=actor,
        note=f"rescheduled from {old_start.isoformat()}",
    )
    log_event(
        action="appointment.reschedule",
        actor=actor,
        clinic=clinic,
        entity_type="appointment",
        entity_id=str(appt.id),
        ip=client_ip(request) if request else None,
        metadata={"old_starts_at": old_start.isoformat()},
    )
    return appt


def check_in_appointment(**kwargs):
    return transition_appointment(**kwargs, to_status=AppointmentStatus.CHECKED_IN)


def start_consultation(**kwargs):
    return transition_appointment(
        **kwargs, to_status=AppointmentStatus.IN_CONSULTATION
    )


def complete_appointment(**kwargs):
    return transition_appointment(**kwargs, to_status=AppointmentStatus.COMPLETED)


def cancel_appointment(**kwargs):
    return transition_appointment(**kwargs, to_status=AppointmentStatus.CANCELLED)


def mark_no_show(**kwargs):
    return transition_appointment(**kwargs, to_status=AppointmentStatus.NO_SHOW)
