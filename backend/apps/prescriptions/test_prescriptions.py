import pytest
from django.db import connection, transaction

from apps.accounts.models import User
from apps.clinics.models import Clinic, ClinicMembership, Role
from apps.core.db import set_clinic_context
from apps.doctors.models import DoctorProfile
from apps.medical_records.models import PatientAllergy
from apps.medical_records.services import create_encounter
from apps.patients.services import create_patient
from apps.prescriptions.models import PrescriptionStatus
from apps.prescriptions.services import (
    RxError,
    assert_no_ai_prescription_path,
    create_draft_prescription,
    issue_prescription,
    revise_prescription,
)

pytestmark = pytest.mark.django_db


@pytest.fixture
def clinic():
    return Clinic.objects.create(name="Rx Clinic", code="RX01")


@pytest.fixture
def doctor_user(clinic):
    u = User.objects.create_user(email="doc.rx@example.com", password="x", full_name="Doc")
    ClinicMembership.objects.create(user=u, clinic=clinic, role=Role.DOCTOR)
    return u


@pytest.fixture
def setup(clinic, doctor_user):
    with transaction.atomic():
        set_clinic_context(clinic.id)
        doctor = DoctorProfile.objects.create(
            clinic=clinic, user=doctor_user, created_by=doctor_user
        )
        patient = create_patient(
            clinic=clinic, actor=doctor_user, full_name="Rx Patient", phone="+919922222222"
        )
        enc = create_encounter(
            clinic=clinic,
            actor=doctor_user,
            patient=patient,
            doctor=doctor,
            clinic_roles=frozenset({Role.DOCTOR}),
        )
        return doctor, patient, enc


def test_issue_immutable_and_revise(clinic, doctor_user, setup):
    doctor, patient, enc = setup
    with transaction.atomic():
        set_clinic_context(clinic.id)
        rx = create_draft_prescription(
            clinic=clinic,
            actor=doctor_user,
            encounter=enc,
            patient=patient,
            doctor=doctor,
            items=[{"drug_name": "Paracetamol", "dose": "500mg", "frequency": "TID"}],
            clinic_roles=frozenset({Role.DOCTOR}),
        )
        issue_prescription(
            clinic=clinic,
            actor=doctor_user,
            prescription_id=rx.id,
            clinic_roles=frozenset({Role.DOCTOR}),
        )
        with pytest.raises(Exception):
            with transaction.atomic():
                with connection.cursor() as c:
                    c.execute(
                        "UPDATE prescriptions_prescription SET notes=%s WHERE id=%s",
                        ["tamper", str(rx.id)],
                    )
        new = revise_prescription(
            clinic=clinic,
            actor=doctor_user,
            prescription_id=rx.id,
            items=[{"drug_name": "Ibuprofen", "dose": "400mg", "frequency": "BID"}],
            clinic_roles=frozenset({Role.DOCTOR}),
        )
        rx.refresh_from_db()
        assert rx.status == PrescriptionStatus.SUPERSEDED
        assert new.supersedes_id == rx.id


def test_allergy_warning_requires_ack(clinic, doctor_user, setup):
    doctor, patient, enc = setup
    with transaction.atomic():
        set_clinic_context(clinic.id)
        PatientAllergy.objects.create(
            clinic=clinic,
            created_by=doctor_user,
            patient=patient,
            substance="Penicillin",
        )
        rx = create_draft_prescription(
            clinic=clinic,
            actor=doctor_user,
            encounter=enc,
            patient=patient,
            doctor=doctor,
            items=[{"drug_name": "Amoxicillin Penicillin", "dose": "250mg", "frequency": "TID"}],
            clinic_roles=frozenset({Role.DOCTOR}),
        )
        with pytest.raises(RxError):
            issue_prescription(
                clinic=clinic,
                actor=doctor_user,
                prescription_id=rx.id,
                clinic_roles=frozenset({Role.DOCTOR}),
            )
        issued = issue_prescription(
            clinic=clinic,
            actor=doctor_user,
            prescription_id=rx.id,
            acknowledge_allergy_warnings=True,
            clinic_roles=frozenset({Role.DOCTOR}),
        )
        assert issued.allergy_ack is True
        assert issued.allergy_warnings


def test_ai_cannot_issue_prescriptions():
    assert assert_no_ai_prescription_path() is True
