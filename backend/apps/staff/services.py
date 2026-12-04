from __future__ import annotations

from datetime import datetime, time, timedelta

from django.contrib.auth import get_user_model
from django.contrib.sessions.models import Session
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.accounts.services import client_ip
from apps.appointments.models import ACTIVE_SLOT_STATUSES, Appointment
from apps.audit.services import log_event
from apps.clinics.models import ClinicMembership, Role
from apps.core.db import set_clinic_context
from apps.doctors.models import DoctorAvailabilityException, DoctorProfile
from apps.staff.models import (
    Attendance,
    LeaveRequest,
    LeaveStatus,
    LeaveType,
    Shift,
    ShiftStatus,
    StaffProfile,
)

User = get_user_model()


class StaffError(Exception):
    pass


def _flush_user_sessions(user_id) -> int:
    """Delete all Django sessions belonging to this user (immediate lockout)."""
    removed = 0
    for session in Session.objects.all():
        data = session.get_decoded()
        if str(data.get("_auth_user_id")) == str(user_id):
            session.delete()
            removed += 1
    return removed


def _active_admin_count(*, clinic) -> int:
    return ClinicMembership.objects.filter(
        clinic=clinic, role=Role.CLINIC_ADMIN, is_active=True
    ).count()


@transaction.atomic
def invite_staff(
    *,
    clinic,
    actor,
    email: str,
    full_name: str,
    role: str,
    password: str,
    employee_code: str = "",
    designation: str = "",
    joined_on=None,
    request=None,
) -> StaffProfile:
    set_clinic_context(clinic.id)
    if role not in Role.values:
        raise StaffError("Invalid role.")
    user, created = User.objects.get_or_create(
        email=email.lower().strip(),
        defaults={"full_name": full_name},
    )
    if created:
        user.set_password(password)
        user.save(update_fields=["password"])
    membership, _ = ClinicMembership.objects.get_or_create(
        user=user,
        clinic=clinic,
        role=role,
        defaults={"is_active": True},
    )
    if not membership.is_active:
        membership.is_active = True
        membership.save(update_fields=["is_active", "updated_at"])
    profile, _ = StaffProfile.objects.get_or_create(
        clinic=clinic,
        user=user,
        defaults={
            "created_by": actor,
            "employee_code": employee_code,
            "designation": designation or role,
            "job_title": designation or role,
            "joined_on": joined_on,
            "is_active": True,
        },
    )
    if not profile.is_active:
        profile.is_active = True
        profile.employee_code = employee_code or profile.employee_code
        profile.designation = designation or profile.designation
        profile.save()
    if role == Role.DOCTOR:
        DoctorProfile.objects.get_or_create(
            clinic=clinic,
            user=user,
            defaults={"created_by": actor, "is_active": True},
        )
    log_event(
        action="staff.invite",
        actor=actor,
        clinic=clinic,
        entity_type="staff_profile",
        entity_id=str(profile.id),
        ip=client_ip(request) if request else None,
        metadata={"role": role, "user_id": str(user.id)},
    )
    return profile


@transaction.atomic
def assign_role(*, clinic, actor, user_id, role: str, request=None) -> ClinicMembership:
    set_clinic_context(clinic.id)
    if role not in Role.values:
        raise StaffError("Invalid role.")
    user = User.objects.get(id=user_id)
    memberships = list(
        ClinicMembership.objects.select_for_update().filter(clinic=clinic, user=user)
    )
    if not memberships:
        raise StaffError("User has no membership in this clinic.")
    was_admin = any(m.role == Role.CLINIC_ADMIN and m.is_active for m in memberships)
    if was_admin and role != Role.CLINIC_ADMIN and _active_admin_count(clinic=clinic) <= 1:
        raise StaffError("Cannot demote the last clinic admin.")
    for m in memberships:
        if m.role == role:
            if not m.is_active:
                m.is_active = True
                m.save(update_fields=["is_active", "updated_at"])
            target = m
            break
    else:
        target = ClinicMembership.objects.create(
            user=user, clinic=clinic, role=role, is_active=True
        )
    for m in memberships:
        if m.id != target.id and m.is_active:
            m.is_active = False
            m.save(update_fields=["is_active", "updated_at"])
    log_event(
        action="staff.role_assign",
        actor=actor,
        clinic=clinic,
        entity_type="user",
        entity_id=str(user.id),
        ip=client_ip(request) if request else None,
        metadata={"role": role},
    )
    return target


@transaction.atomic
def deactivate_staff(*, clinic, actor, user_id, request=None) -> StaffProfile:
    set_clinic_context(clinic.id)
    user = User.objects.get(id=user_id)
    memberships = list(
        ClinicMembership.objects.select_for_update().filter(
            clinic=clinic, user=user, is_active=True
        )
    )
    if any(m.role == Role.CLINIC_ADMIN for m in memberships):
        if _active_admin_count(clinic=clinic) <= 1:
            raise StaffError("Cannot deactivate the last clinic admin.")
    for m in memberships:
        m.is_active = False
        m.save(update_fields=["is_active", "updated_at"])
    profile = StaffProfile.objects.select_for_update().get(clinic=clinic, user=user)
    profile.is_active = False
    profile.save(update_fields=["is_active", "updated_at"])
    DoctorProfile.objects.filter(clinic=clinic, user=user, is_active=True).update(
        is_active=False
    )
    flushed = _flush_user_sessions(user.id)
    log_event(
        action="staff.deactivate",
        actor=actor,
        clinic=clinic,
        entity_type="staff_profile",
        entity_id=str(profile.id),
        ip=client_ip(request) if request else None,
        metadata={"sessions_flushed": flushed},
    )
    return profile


@transaction.atomic
def create_shift(*, clinic, actor, staff_id, starts_at, ends_at, request=None) -> Shift:
    set_clinic_context(clinic.id)
    staff = StaffProfile.objects.get(clinic=clinic, id=staff_id, is_active=True)
    try:
        shift = Shift.objects.create(
            clinic=clinic,
            created_by=actor,
            staff=staff,
            starts_at=starts_at,
            ends_at=ends_at,
            status=ShiftStatus.SCHEDULED,
        )
    except IntegrityError as exc:
        raise StaffError("Shift overlaps an existing scheduled shift.") from exc
    log_event(
        action="staff.shift_create",
        actor=actor,
        clinic=clinic,
        entity_type="shift",
        entity_id=str(shift.id),
        ip=client_ip(request) if request else None,
    )
    return shift


@transaction.atomic
def check_in(*, clinic, actor, staff_id=None, source="manual", request=None) -> Attendance:
    set_clinic_context(clinic.id)
    if staff_id:
        staff = StaffProfile.objects.get(clinic=clinic, id=staff_id, is_active=True)
    else:
        staff = StaffProfile.objects.get(clinic=clinic, user=actor, is_active=True)
    try:
        row = Attendance.objects.create(
            clinic=clinic,
            created_by=actor,
            staff=staff,
            check_in=timezone.now(),
            source=source,
        )
    except IntegrityError as exc:
        raise StaffError("Already checked in (open attendance exists).") from exc
    log_event(
        action="staff.check_in",
        actor=actor,
        clinic=clinic,
        entity_type="attendance",
        entity_id=str(row.id),
        ip=client_ip(request) if request else None,
    )
    return row


@transaction.atomic
def check_out(*, clinic, actor, staff_id=None, request=None) -> Attendance:
    set_clinic_context(clinic.id)
    if staff_id:
        staff = StaffProfile.objects.get(clinic=clinic, id=staff_id)
    else:
        staff = StaffProfile.objects.get(clinic=clinic, user=actor)
    row = (
        Attendance.objects.select_for_update()
        .filter(clinic=clinic, staff=staff, check_out__isnull=True)
        .first()
    )
    if row is None:
        raise StaffError("No open attendance to check out.")
    row.check_out = timezone.now()
    row.save(update_fields=["check_out", "updated_at"])
    log_event(
        action="staff.check_out",
        actor=actor,
        clinic=clinic,
        entity_type="attendance",
        entity_id=str(row.id),
        ip=client_ip(request) if request else None,
    )
    return row


@transaction.atomic
def request_leave(
    *,
    clinic,
    actor,
    staff_id,
    leave_type: str,
    starts_on,
    ends_on,
    reason: str = "",
    request=None,
) -> LeaveRequest:
    set_clinic_context(clinic.id)
    staff = StaffProfile.objects.get(clinic=clinic, id=staff_id, is_active=True)
    if leave_type not in LeaveType.values:
        raise StaffError("Invalid leave type.")
    if ends_on < starts_on:
        raise StaffError("ends_on must be on or after starts_on.")
    leave = LeaveRequest.objects.create(
        clinic=clinic,
        created_by=actor,
        staff=staff,
        leave_type=leave_type,
        starts_on=starts_on,
        ends_on=ends_on,
        reason=reason,
        status=LeaveStatus.PENDING,
    )
    log_event(
        action="staff.leave_request",
        actor=actor,
        clinic=clinic,
        entity_type="leave_request",
        entity_id=str(leave.id),
        ip=client_ip(request) if request else None,
    )
    return leave


def _conflicting_appointments(*, clinic, doctor, starts_on, ends_on):
    tz = timezone.get_current_timezone()
    start = timezone.make_aware(datetime.combine(starts_on, time.min), tz)
    end = timezone.make_aware(datetime.combine(ends_on + timedelta(days=1), time.min), tz)
    return list(
        Appointment.objects.filter(
            clinic=clinic,
            doctor=doctor,
            status__in=ACTIVE_SLOT_STATUSES,
            starts_at__lt=end,
            ends_at__gt=start,
        ).values_list("id", flat=True)
    )


@transaction.atomic
def approve_leave(*, clinic, actor, leave_id, request=None) -> tuple[LeaveRequest, list]:
    set_clinic_context(clinic.id)
    leave = LeaveRequest.objects.select_for_update().get(clinic=clinic, id=leave_id)
    if leave.status != LeaveStatus.PENDING:
        raise StaffError(f"Cannot approve leave in status {leave.status}.")
    leave.status = LeaveStatus.APPROVED
    leave.decided_by = actor
    leave.decided_at = timezone.now()
    leave.save(update_fields=["status", "decided_by", "decided_at", "updated_at"])
    conflicts: list = []
    doctor = DoctorProfile.objects.filter(
        clinic=clinic, user=leave.staff.user, is_active=True
    ).first()
    if doctor:
        day = leave.starts_on
        while day <= leave.ends_on:
            DoctorAvailabilityException.objects.get_or_create(
                clinic=clinic,
                doctor=doctor,
                date=day,
                reason=DoctorAvailabilityException.Reason.LEAVE,
                defaults={
                    "created_by": actor,
                    "note": f"leave:{leave.id}",
                },
            )
            day += timedelta(days=1)
        conflicts = [str(i) for i in _conflicting_appointments(
            clinic=clinic,
            doctor=doctor,
            starts_on=leave.starts_on,
            ends_on=leave.ends_on,
        )]
    log_event(
        action="staff.leave_approve",
        actor=actor,
        clinic=clinic,
        entity_type="leave_request",
        entity_id=str(leave.id),
        ip=client_ip(request) if request else None,
        metadata={"conflict_count": len(conflicts)},
    )
    return leave, conflicts


@transaction.atomic
def reject_leave(*, clinic, actor, leave_id, request=None) -> LeaveRequest:
    set_clinic_context(clinic.id)
    leave = LeaveRequest.objects.select_for_update().get(clinic=clinic, id=leave_id)
    if leave.status != LeaveStatus.PENDING:
        raise StaffError(f"Cannot reject leave in status {leave.status}.")
    leave.status = LeaveStatus.REJECTED
    leave.decided_by = actor
    leave.decided_at = timezone.now()
    leave.save(update_fields=["status", "decided_by", "decided_at", "updated_at"])
    log_event(
        action="staff.leave_reject",
        actor=actor,
        clinic=clinic,
        entity_type="leave_request",
        entity_id=str(leave.id),
        ip=client_ip(request) if request else None,
    )
    return leave


@transaction.atomic
def cancel_leave(*, clinic, actor, leave_id, request=None) -> LeaveRequest:
    set_clinic_context(clinic.id)
    leave = LeaveRequest.objects.select_for_update().get(clinic=clinic, id=leave_id)
    if leave.status not in {LeaveStatus.PENDING, LeaveStatus.APPROVED}:
        raise StaffError(f"Cannot cancel leave in status {leave.status}.")
    leave.status = LeaveStatus.CANCELLED
    leave.decided_by = actor
    leave.decided_at = timezone.now()
    leave.save(update_fields=["status", "decided_by", "decided_at", "updated_at"])
    log_event(
        action="staff.leave_cancel",
        actor=actor,
        clinic=clinic,
        entity_type="leave_request",
        entity_id=str(leave.id),
        ip=client_ip(request) if request else None,
    )
    return leave
