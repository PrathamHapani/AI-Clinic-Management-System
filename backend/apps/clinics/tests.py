import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from apps.accounts.models import User
from apps.clinics.models import Clinic, ClinicMembership, Role

pytestmark = pytest.mark.django_db


@pytest.fixture
def user():
    return User.objects.create_user(email="doc@example.com", password="x", full_name="Dr Doc")


@pytest.fixture
def clinic():
    return Clinic.objects.create(name="Sunrise Clinic", code="SUN")


def test_one_user_can_hold_two_roles_in_a_clinic(user, clinic):
    ClinicMembership.objects.create(user=user, clinic=clinic, role=Role.DOCTOR)
    ClinicMembership.objects.create(user=user, clinic=clinic, role=Role.CLINIC_ADMIN)
    assert user.memberships.count() == 2


def test_same_role_twice_is_rejected(user, clinic):
    ClinicMembership.objects.create(user=user, clinic=clinic, role=Role.DOCTOR)
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            ClinicMembership.objects.create(user=user, clinic=clinic, role=Role.DOCTOR)


def test_one_user_can_work_in_two_clinics(user, clinic):
    other = Clinic.objects.create(name="Moonlight Clinic", code="MOON")
    ClinicMembership.objects.create(user=user, clinic=clinic, role=Role.DOCTOR)
    ClinicMembership.objects.create(user=user, clinic=other, role=Role.DOCTOR)
    assert user.memberships.count() == 2


def test_clinic_code_format_is_checked():
    with pytest.raises(ValidationError):
        Clinic(name="Bad", code="bad code").full_clean()