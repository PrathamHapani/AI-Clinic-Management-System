from datetime import timedelta

import pytest
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import User
from apps.clinics.models import Clinic, ClinicMembership, Role
from apps.core.db import set_clinic_context
from apps.patient_portal.models import PortalAccess, Relationship
from apps.patient_portal.services import (
    GENERIC_VERIFY_MSG,
    PortalError,
    assert_patient_access,
    confirm_verification,
    register_portal_user,
    start_verification,
)
from apps.patients.services import create_patient
from apps.staff.models import StaffProfile

pytestmark = pytest.mark.django_db


def test_idor_and_unverified_blocked():
    clinic = Clinic.objects.create(name="Port C", code="PORT1", timezone="Asia/Kolkata")
    admin = User.objects.create_user(email="admin.port@example.com", password="x", full_name="A")
    ClinicMembership.objects.create(user=admin, clinic=clinic, role=Role.CLINIC_ADMIN)
    with transaction.atomic():
        set_clinic_context(clinic.id)
        StaffProfile.objects.create(clinic=clinic, user=admin, created_by=admin)
        p1 = create_patient(clinic=clinic, actor=admin, full_name="One", phone="+919922222221")
        p2 = create_patient(clinic=clinic, actor=admin, full_name="Two", phone="+919922222222")
    user = register_portal_user(email="portal@example.com", full_name="Portal", password="Pass-12345!")
    with pytest.raises(PortalError):
        assert_patient_access(user=user, patient_id=p1.id)
    PortalAccess.objects.create(
        user=user,
        patient=p1,
        clinic=clinic,
        relationship=Relationship.SELF,
        verified_at=timezone.now(),
    )
    access = assert_patient_access(user=user, patient_id=p1.id)
    assert access.patient_id == p1.id
    with pytest.raises(PortalError):
        assert_patient_access(user=user, patient_id=p2.id)


def test_verification_no_enumeration():
    clinic = Clinic.objects.create(name="Port2", code="PORT2", timezone="Asia/Kolkata")
    user = register_portal_user(email="p2@example.com", full_name="P2", password="Pass-12345!")
    with transaction.atomic():
        set_clinic_context(clinic.id)
        msg, challenge = start_verification(
            clinic=clinic, user=user, phone="+919900000099"
        )
    assert msg == GENERIC_VERIFY_MSG
    with pytest.raises(PortalError):
        confirm_verification(
            clinic=clinic, user=user, challenge_id=challenge.id, code="000000"
        )
