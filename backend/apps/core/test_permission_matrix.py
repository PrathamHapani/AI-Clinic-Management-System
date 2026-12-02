import pytest

from apps.accounts.models import User
from apps.clinics.models import Clinic, ClinicMembership, Role
from apps.core.permission_matrix import (
    PATIENT,
    PATIENT_DATA_CODES,
    PERMISSION_CODES,
    PLATFORM_ADMIN,
    ROLE_PERMISSIONS,
    role_has_permission,
)
from apps.core.services import grant_emergency_access, has_permission

pytestmark = pytest.mark.django_db

ALL_ROLES = (
    PLATFORM_ADMIN,
    Role.CLINIC_ADMIN,
    Role.DOCTOR,
    Role.RECEPTIONIST,
    Role.NURSE,
    Role.PHARMACIST,
    Role.LAB_TECH,
    Role.ACCOUNTANT,
    PATIENT,
)


@pytest.mark.parametrize("role", ALL_ROLES)
@pytest.mark.parametrize("code", PERMISSION_CODES)
def test_role_permission_matrix_cell(role, code):
    expected = role_has_permission(role, code)
    assert (code in ROLE_PERMISSIONS[role]) is expected


def test_platform_admin_has_no_patient_data_by_default():
    for code in PATIENT_DATA_CODES:
        assert role_has_permission(PLATFORM_ADMIN, code) is False


def test_emergency_access_allows_patient_data_temporarily():
    admin = User.objects.create_user(
        email="platform@example.com",
        password="x",
        full_name="Platform",
        is_platform_admin=True,
    )
    clinic = Clinic.objects.create(name="Break Glass", code="BRK")
    assert (
        has_permission(
            user=admin,
            clinic=clinic,
            clinic_roles=frozenset(),
            code="patients.manage",
        )
        is False
    )
    grant_emergency_access(
        actor=admin,
        target_user=admin,
        clinic=clinic,
        reason="Suspected ransomware incident review",
        hours=1,
    )
    assert (
        has_permission(
            user=admin,
            clinic=clinic,
            clinic_roles=frozenset(),
            code="patients.manage",
        )
        is True
    )


def test_doctor_allow_and_deny_examples():
    user = User.objects.create_user(email="doc2@example.com", password="x", full_name="Doc")
    clinic = Clinic.objects.create(name="Matrix Clinic", code="MTX")
    ClinicMembership.objects.create(user=user, clinic=clinic, role=Role.DOCTOR)
    roles = frozenset({Role.DOCTOR})
    assert has_permission(user=user, clinic=clinic, clinic_roles=roles, code="clinical.manage")
    assert not has_permission(
        user=user, clinic=clinic, clinic_roles=roles, code="billing.refund_payment"
    )
