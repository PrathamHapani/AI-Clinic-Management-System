from __future__ import annotations

from apps.medical_records.models import (
    Encounter,
    PatientAllergy,
    PatientCondition,
)


def patient_history(*, clinic, patient_id) -> dict:
    encounters = (
        Encounter.objects.filter(clinic=clinic, patient_id=patient_id)
        .prefetch_related("vitals", "diagnoses", "addenda")
        .order_by("-created_at")
    )
    allergies = PatientAllergy.objects.filter(
        clinic=clinic, patient_id=patient_id, is_active=True
    )
    conditions = PatientCondition.objects.filter(
        clinic=clinic, patient_id=patient_id, is_active=True
    )
    return {
        "allergies": [
            {"id": str(a.id), "substance": a.substance, "reaction": a.reaction}
            for a in allergies
        ],
        "conditions": [
            {"id": str(c.id), "name": c.name, "noted_on": c.noted_on}
            for c in conditions
        ],
        "encounters": [
            {
                "id": str(e.id),
                "status": e.status,
                "doctor_id": str(e.doctor_id),
                "signed_at": e.signed_at,
                "chief_complaint": e.chief_complaint if e.status == "signed" else e.chief_complaint,
                "vitals": [
                    {
                        "pulse": v.pulse,
                        "systolic_bp": v.systolic_bp,
                        "diastolic_bp": v.diastolic_bp,
                        "temperature_c": v.temperature_c,
                        "spo2": v.spo2,
                        "weight_kg": v.weight_kg,
                        "height_cm": v.height_cm,
                    }
                    for v in e.vitals.all()
                ],
                "diagnoses": [
                    {
                        "code": d.code,
                        "text": d.text,
                        "diagnosis_type": d.diagnosis_type,
                    }
                    for d in e.diagnoses.all()
                ],
                "addenda": [
                    {"text": a.text, "author_id": str(a.author_id), "at": a.created_at}
                    for a in e.addenda.all()
                ],
            }
            for e in encounters
        ],
    }
