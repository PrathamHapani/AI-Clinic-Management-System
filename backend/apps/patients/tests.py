import pytest
from django.core.exceptions import ValidationError

from apps.accounts.models import User
from apps.clinics.models import Clinic
from apps.core.db import set_clinic_context
from apps.patients.models import Patient, Sex

pytestmark = pytest.mark.django_db


@pytest.fixture
def user():
    return User.objects.create_user(
        email="reg@example.com", password="x", full_name="Registrar"
    )


@pytest.fixture
def clinic():
    return Clinic.objects.create(name="Patient Clinic", code="PAT1")


def test_patient_requires_clinic_and_mrn_unique(user, clinic):
    set_clinic_context(clinic.id)
    Patient.objects.create(
        clinic=clinic,
        created_by=user,
        mrn="PAT1-0001",
        full_name="Demo Patient One",
        sex=Sex.FEMALE,
        phone="+919800000001",
    )
    with pytest.raises(Exception):
        Patient.objects.create(
            clinic=clinic,
            created_by=user,
            mrn="PAT1-0001",
            full_name="Duplicate MRN",
        )


def test_phone_validator():
    p = Patient(
        mrn="X",
        full_name="Bad Phone",
        phone="not-a-phone",
    )
    with pytest.raises(ValidationError):
        p.full_clean()
