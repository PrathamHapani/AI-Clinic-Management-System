from __future__ import annotations

from django.db.models import Q, QuerySet

from apps.patients.models import Patient


def patients_for_clinic(*, clinic) -> QuerySet[Patient]:
    return (
        Patient.objects.filter(clinic=clinic)
        .select_related("clinic", "created_by")
        .order_by("full_name", "mrn")
    )


def get_patient(*, clinic, patient_id) -> Patient | None:
    return patients_for_clinic(clinic=clinic).filter(id=patient_id).first()


def search_patients(*, clinic, query: str = "", active_only: bool = True) -> QuerySet[Patient]:
    qs = patients_for_clinic(clinic=clinic)
    if active_only:
        qs = qs.filter(is_active=True)
    query = (query or "").strip()
    if query:
        qs = qs.filter(
            Q(full_name__icontains=query)
            | Q(mrn__icontains=query)
            | Q(phone__icontains=query)
            | Q(email__icontains=query)
        )
    return qs
