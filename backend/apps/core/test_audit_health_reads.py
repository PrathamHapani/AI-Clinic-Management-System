"""Patient-related reads must leave an audit row without sensitive metadata."""

from __future__ import annotations

import pytest
from django.db import transaction
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.audit.models import AuditEvent
from apps.audit.services import _BLOCKED_METADATA_KEYS
from apps.clinics.models import Clinic, ClinicMembership, Role
from apps.core.db import set_clinic_context
from apps.patients.services import create_patient
from apps.staff.models import StaffProfile

pytestmark = pytest.mark.django_db


def test_patient_detail_read_is_audited_without_secrets():
    clinic = Clinic.objects.create(name="Aud C", code="AUDC1", timezone="Asia/Kolkata")
    doc = User.objects.create_user(email="doc.aud@example.com", password="x", full_name="Doc")
    ClinicMembership.objects.create(user=doc, clinic=clinic, role=Role.DOCTOR)
    with transaction.atomic():
        set_clinic_context(clinic.id)
        StaffProfile.objects.create(clinic=clinic, user=doc, created_by=doc)
        patient = create_patient(
            clinic=clinic, actor=doc, full_name="Aud Pat", phone="+919900000201"
        )
    client = APIClient()
    client.force_login(doc)
    before = AuditEvent.objects.count()
    resp = client.get(f"/api/patients/{patient.id}/", HTTP_X_CLINIC_ID=str(clinic.id))
    assert resp.status_code == 200
    assert AuditEvent.objects.count() > before
    events = AuditEvent.objects.filter(
        clinic=clinic, entity_id=str(patient.id)
    ).order_by("-at")
    assert events.exists()
    for ev in events[:5]:
        meta_keys = {k.lower() for k in (ev.metadata or {}).keys()}
        assert not meta_keys.intersection(_BLOCKED_METADATA_KEYS)
        blob = str(ev.metadata).lower()
        assert "password" not in blob
        assert "token" not in blob
