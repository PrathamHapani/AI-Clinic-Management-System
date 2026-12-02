from __future__ import annotations

from django.db import transaction

from apps.accounts.services import client_ip
from apps.audit.services import log_event, log_patient_record_read
from apps.clinics.models import NumberSequence
from apps.core.db import set_clinic_context
from apps.patients.models import Patient
from apps.patients.selectors import get_patient


def _format_mrn(*, clinic_code: str, value: int) -> str:
    return f"{clinic_code}-{value:04d}"


def _next_mrn(*, clinic, actor) -> str:
    """Increment MRN sequence in the current transaction (caller must be atomic)."""
    set_clinic_context(clinic.id)
    seq, _ = NumberSequence.objects.select_for_update().get_or_create(
        clinic=clinic,
        kind="mrn",
        period="",
        defaults={"last_value": 0, "created_by": actor},
    )
    seq.last_value += 1
    seq.save(update_fields=["last_value", "updated_at"])
    return _format_mrn(clinic_code=clinic.code, value=seq.last_value)


@transaction.atomic
def create_patient(*, clinic, actor, request=None, **fields) -> Patient:
    mrn = _next_mrn(clinic=clinic, actor=actor)
    patient = Patient.objects.create(
        clinic=clinic,
        created_by=actor,
        mrn=mrn,
        **fields,
    )
    log_event(
        action="patient.create",
        actor=actor,
        clinic=clinic,
        entity_type="patient",
        entity_id=str(patient.id),
        ip=client_ip(request) if request is not None else None,
        metadata={"mrn": patient.mrn},
    )
    return patient


@transaction.atomic
def update_patient(*, clinic, actor, patient_id, request=None, **fields) -> Patient:
    set_clinic_context(clinic.id)
    patient = get_patient(clinic=clinic, patient_id=patient_id)
    if patient is None:
        raise Patient.DoesNotExist("Patient not found in this clinic.")
    fields.pop("mrn", None)
    fields.pop("clinic", None)
    fields.pop("clinic_id", None)
    for key, value in fields.items():
        setattr(patient, key, value)
    patient.save()
    log_event(
        action="patient.update",
        actor=actor,
        clinic=clinic,
        entity_type="patient",
        entity_id=str(patient.id),
        ip=client_ip(request) if request is not None else None,
        metadata={"fields": sorted(fields.keys())},
    )
    return patient


@transaction.atomic
def deactivate_patient(*, clinic, actor, patient_id, request=None) -> Patient:
    return update_patient(
        clinic=clinic,
        actor=actor,
        patient_id=patient_id,
        request=request,
        is_active=False,
    )


def audit_patient_read(*, clinic, actor, patient, request=None) -> None:
    log_patient_record_read(
        actor=actor,
        clinic=clinic,
        entity_type="patient",
        entity_id=str(patient.id),
        ip=client_ip(request) if request is not None else None,
        metadata={"mrn": patient.mrn},
    )
