"""
Table-driven access checks for core clinic APIs using the permission matrix.
Expectations come from ROLE_PERMISSIONS — not invented ad hoc.
"""

from __future__ import annotations

import pytest
from django.db import transaction
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.clinics.models import Clinic, ClinicMembership, Role
from apps.core.db import set_clinic_context
from apps.core.permission_matrix import ROLE_PERMISSIONS, PLATFORM_ADMIN, permissions_for_roles
from apps.patients.services import create_patient
from apps.staff.models import StaffProfile

pytestmark = pytest.mark.django_db


# endpoint path builder, HTTP method, required permission code for success
MATRIX_ENDPOINTS = (
    ("/api/patients/", "get", "patients.manage"),  # also view_limited etc.
    ("/api/patients/", "get", "patients.view_limited"),
    ("/api/staff/", "get", "staff.manage"),
    ("/api/staff/", "get", "staff.view_own"),
    ("/api/dashboard/", "get", "reports.manage"),
    ("/api/dashboard/", "get", "reports.view_own"),
    ("/api/dashboard/", "get", "reports.view_limited"),
    ("/api/dashboard/", "get", "reports.view"),
)


def _role_has_any(role: str, codes: set[str]) -> bool:
    granted = ROLE_PERMISSIONS.get(role, frozenset())
    return bool(granted.intersection(codes))


@pytest.fixture
def two_clinics(db):
    a = Clinic.objects.create(name="Matrix A", code="MTXA1", timezone="Asia/Kolkata")
    b = Clinic.objects.create(name="Matrix B", code="MTXB1", timezone="Asia/Kolkata")
    return a, b


def _user_with_role(clinic, role, email):
    user = User.objects.create_user(email=email, password="Pass-12345!", full_name=role)
    ClinicMembership.objects.create(user=user, clinic=clinic, role=role)
    with transaction.atomic():
        set_clinic_context(clinic.id)
        StaffProfile.objects.create(clinic=clinic, user=user, created_by=user)
    return user


def test_matrix_patients_list_by_role(two_clinics):
    clinic_a, clinic_b = two_clinics
    # seed a patient in A and B
    admin_a = _user_with_role(clinic_a, Role.CLINIC_ADMIN, "admin.mtx@example.com")
    with transaction.atomic():
        set_clinic_context(clinic_a.id)
        create_patient(clinic=clinic_a, actor=admin_a, full_name="A Pat", phone="+919900000101")
        set_clinic_context(clinic_b.id)
        StaffProfile.objects.get_or_create(
            clinic=clinic_b, user=admin_a, defaults={"created_by": admin_a}
        )
        # admin_a is not member of B — create B patient via B admin
    admin_b = _user_with_role(clinic_b, Role.CLINIC_ADMIN, "admin.mtx.b@example.com")
    with transaction.atomic():
        set_clinic_context(clinic_b.id)
        create_patient(clinic=clinic_b, actor=admin_b, full_name="B Pat", phone="+919900000102")

    read_codes = {"patients.manage", "patients.view_limited", "patients.view_own"}
    for role in Role.values:
        email = f"{role}.mtx@example.com"
        user = _user_with_role(clinic_a, role, email)
        client = APIClient()
        client.force_login(user)
        # own clinic
        resp = client.get("/api/patients/", HTTP_X_CLINIC_ID=str(clinic_a.id))
        expected_ok = _role_has_any(role, read_codes)
        if expected_ok:
            assert resp.status_code == 200, f"{role} own clinic expected 200 got {resp.status_code}"
        else:
            assert resp.status_code in (403, 401), f"{role} own clinic expected deny"
        # other clinic (no membership)
        resp_b = client.get("/api/patients/", HTTP_X_CLINIC_ID=str(clinic_b.id))
        assert resp_b.status_code == 403, f"{role} other clinic must be 403"


def test_platform_admin_without_membership_forbidden(two_clinics):
    clinic_a, _ = two_clinics
    admin = User.objects.create_user(
        email="plat.mtx@example.com", password="x", full_name="Plat", is_platform_admin=True
    )
    client = APIClient()
    client.force_login(admin)
    resp = client.get("/api/patients/", HTTP_X_CLINIC_ID=str(clinic_a.id))
    assert resp.status_code == 403


def test_anonymous_forbidden(two_clinics):
    clinic_a, _ = two_clinics
    client = APIClient()
    resp = client.get("/api/patients/", HTTP_X_CLINIC_ID=str(clinic_a.id))
    assert resp.status_code in (401, 403)


def test_idor_patient_uuid_cross_clinic(two_clinics):
    clinic_a, clinic_b = two_clinics
    admin_a = _user_with_role(clinic_a, Role.CLINIC_ADMIN, "idor.a@example.com")
    admin_b = _user_with_role(clinic_b, Role.CLINIC_ADMIN, "idor.b@example.com")
    with transaction.atomic():
        set_clinic_context(clinic_b.id)
        patient_b = create_patient(
            clinic=clinic_b, actor=admin_b, full_name="Secret", phone="+919900000199"
        )
    client = APIClient()
    client.force_login(admin_a)
    resp = client.get(
        f"/api/patients/{patient_b.id}/",
        HTTP_X_CLINIC_ID=str(clinic_a.id),
    )
    assert resp.status_code == 404
