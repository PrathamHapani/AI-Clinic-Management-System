from __future__ import annotations

from django.db import connection, transaction
from django.utils import timezone

from apps.accounts.services import client_ip
from apps.appointments.models import AppointmentStatus
from apps.appointments.services import (
    check_in_appointment,
    complete_appointment,
    start_consultation,
)
from apps.audit.services import log_event, log_patient_record_read
from apps.clinics.models import Role
from apps.core.db import set_clinic_context
from apps.medical_records.models import (
    Diagnosis,
    Encounter,
    EncounterAddendum,
    EncounterStatus,
    PatientAllergy,
    VitalSign,
)


class EMRError(Exception):
    pass


@transaction.atomic
def create_encounter(
    *,
    clinic,
    actor,
    patient,
    doctor,
    appointment=None,
    clinic_roles=None,
    request=None,
    **fields,
) -> Encounter:
    set_clinic_context(clinic.id)
    if Role.DOCTOR not in (clinic_roles or ()):
        raise EMRError("Only a doctor may create clinical encounters.")
    enc = Encounter.objects.create(
        clinic=clinic,
        created_by=actor,
        patient=patient,
        doctor=doctor,
        appointment=appointment,
        status=EncounterStatus.DRAFT,
        **fields,
    )
    if appointment is not None:
        if appointment.status == AppointmentStatus.SCHEDULED:
            check_in_appointment(
                clinic=clinic, actor=actor, appointment_id=appointment.id, request=request
            )
            appointment.refresh_from_db()
        if appointment.status == AppointmentStatus.CHECKED_IN:
            start_consultation(
                clinic=clinic, actor=actor, appointment_id=appointment.id, request=request
            )
    log_event(
        action="encounter.create",
        actor=actor,
        clinic=clinic,
        entity_type="encounter",
        entity_id=str(enc.id),
        ip=client_ip(request) if request else None,
    )
    return enc


@transaction.atomic
def update_draft_encounter(*, clinic, actor, encounter_id, request=None, **fields) -> Encounter:
    set_clinic_context(clinic.id)
    enc = Encounter.objects.select_for_update().filter(clinic=clinic, id=encounter_id).first()
    if enc is None:
        raise Encounter.DoesNotExist
    if enc.status != EncounterStatus.DRAFT:
        raise EMRError("Signed encounters cannot be edited; add an addendum.")
    for k, v in fields.items():
        if k in {"chief_complaint", "examination", "assessment", "plan"}:
            setattr(enc, k, v)
    enc.save()
    log_event(
        action="encounter.update",
        actor=actor,
        clinic=clinic,
        entity_type="encounter",
        entity_id=str(enc.id),
        ip=client_ip(request) if request else None,
        metadata={"fields": sorted(fields.keys())},
    )
    return enc


@transaction.atomic
def sign_encounter(*, clinic, actor, encounter_id, clinic_roles=None, request=None) -> Encounter:
    set_clinic_context(clinic.id)
    if Role.DOCTOR not in (clinic_roles or ()):
        raise EMRError("Only a doctor may sign an encounter.")
    enc = Encounter.objects.select_for_update().filter(clinic=clinic, id=encounter_id).first()
    if enc is None:
        raise Encounter.DoesNotExist
    if enc.status != EncounterStatus.DRAFT:
        raise EMRError("Encounter is already signed.")
    if enc.doctor.user_id != actor.id and Role.CLINIC_ADMIN not in (clinic_roles or ()):
        raise EMRError("Only the treating doctor may sign this encounter.")
    enc.status = EncounterStatus.SIGNED
    enc.signed_at = timezone.now()
    enc.signed_by = actor
    enc.save(update_fields=["status", "signed_at", "signed_by", "updated_at"])
    if enc.appointment_id:
        try:
            complete_appointment(
                clinic=clinic,
                actor=actor,
                appointment_id=enc.appointment_id,
                request=request,
            )
        except Exception:
            # Appointment may already be completed / illegal transition — do not block sign
            pass
    log_event(
        action="encounter.sign",
        actor=actor,
        clinic=clinic,
        entity_type="encounter",
        entity_id=str(enc.id),
        ip=client_ip(request) if request else None,
    )
    return enc


@transaction.atomic
def add_addendum(*, clinic, actor, encounter_id, text: str, request=None) -> EncounterAddendum:
    set_clinic_context(clinic.id)
    enc = Encounter.objects.filter(clinic=clinic, id=encounter_id).first()
    if enc is None:
        raise Encounter.DoesNotExist
    if enc.status != EncounterStatus.SIGNED:
        raise EMRError("Addenda are only allowed on signed encounters.")
    addendum = EncounterAddendum.objects.create(
        clinic=clinic, encounter=enc, text=text, author=actor
    )
    log_event(
        action="encounter.addendum",
        actor=actor,
        clinic=clinic,
        entity_type="encounter",
        entity_id=str(enc.id),
        ip=client_ip(request) if request else None,
    )
    return addendum


@transaction.atomic
def add_vitals(*, clinic, actor, encounter_id, request=None, **readings) -> VitalSign:
    set_clinic_context(clinic.id)
    enc = Encounter.objects.filter(clinic=clinic, id=encounter_id).first()
    if enc is None:
        raise Encounter.DoesNotExist
    vital = VitalSign.objects.create(
        clinic=clinic, created_by=actor, encounter=enc, **readings
    )
    log_event(
        action="encounter.vitals",
        actor=actor,
        clinic=clinic,
        entity_type="vital_sign",
        entity_id=str(vital.id),
        ip=client_ip(request) if request else None,
    )
    return vital


@transaction.atomic
def add_diagnosis(*, clinic, actor, encounter_id, text, code="", diagnosis_type="primary", request=None):
    set_clinic_context(clinic.id)
    enc = Encounter.objects.filter(clinic=clinic, id=encounter_id).first()
    if enc is None:
        raise Encounter.DoesNotExist
    if enc.status == EncounterStatus.SIGNED:
        raise EMRError("Cannot add diagnosis to a signed encounter; use addendum.")
    dx = Diagnosis.objects.create(
        clinic=clinic,
        created_by=actor,
        encounter=enc,
        text=text,
        code=code,
        diagnosis_type=diagnosis_type,
    )
    return dx


@transaction.atomic
def add_allergy(*, clinic, actor, patient, substance, reaction="", request=None):
    set_clinic_context(clinic.id)
    return PatientAllergy.objects.create(
        clinic=clinic,
        created_by=actor,
        patient=patient,
        substance=substance,
        reaction=reaction,
    )


def read_encounter(*, clinic, actor, encounter_id, request=None) -> Encounter:
    set_clinic_context(clinic.id)
    enc = (
        Encounter.objects.filter(clinic=clinic, id=encounter_id)
        .prefetch_related("vitals", "diagnoses", "addenda")
        .first()
    )
    if enc is None:
        raise Encounter.DoesNotExist
    log_patient_record_read(
        actor=actor,
        clinic=clinic,
        entity_type="encounter",
        entity_id=str(enc.id),
        ip=client_ip(request) if request else None,
    )
    return enc


def assert_signed_locked_raw(encounter_id):
    """Used in tests: raw SQL update must fail on signed encounters."""
    with connection.cursor() as cursor:
        cursor.execute(
            "UPDATE medical_records_encounter SET plan = %s WHERE id = %s",
            ["tampered", str(encounter_id)],
        )
