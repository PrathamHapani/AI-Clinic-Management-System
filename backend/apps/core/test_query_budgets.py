"""Query-count budgets for main list endpoints (guards against N+1 regressions)."""

from __future__ import annotations

import pytest
from django.db import connection, transaction
from django.test.utils import CaptureQueriesContext
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.clinics.models import Clinic, ClinicMembership, Role
from apps.core.db import set_clinic_context
from apps.patients.services import create_patient
from apps.staff.models import StaffProfile

pytestmark = pytest.mark.django_db


def test_patient_list_query_budget():
    clinic = Clinic.objects.create(name="Q C", code="QBUD1", timezone="Asia/Kolkata")
    admin = User.objects.create_user(email="admin.q@example.com", password="x", full_name="A")
    ClinicMembership.objects.create(user=admin, clinic=clinic, role=Role.CLINIC_ADMIN)
    with transaction.atomic():
        set_clinic_context(clinic.id)
        StaffProfile.objects.create(clinic=clinic, user=admin, created_by=admin)
        for i in range(5):
            create_patient(
                clinic=clinic,
                actor=admin,
                full_name=f"P{i}",
                phone=f"+91990000{1000+i}",
            )
    client = APIClient()
    client.force_login(admin)
    with CaptureQueriesContext(connection) as ctx:
        resp = client.get("/api/patients/", HTTP_X_CLINIC_ID=str(clinic.id))
    assert resp.status_code == 200
    assert "results" in resp.json()
    # Auth + clinic membership + patient page — keep a modest ceiling
    assert len(ctx) <= 20, f"too many queries: {len(ctx)}"
