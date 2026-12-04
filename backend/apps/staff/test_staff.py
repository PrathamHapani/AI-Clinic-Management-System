from datetime import timedelta
from decimal import Decimal

import pytest
from django.contrib.sessions.backends.db import SessionStore
from django.db import transaction
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.appointments.services import book_appointment
from apps.audit.models import AuditEvent
from apps.clinics.models import Clinic, ClinicMembership, Role
from apps.core.db import set_clinic_context
from apps.doctors.models import DoctorAvailabilityException, DoctorProfile
from apps.patients.services import create_patient
from apps.staff.models import LeaveStatus, LeaveType, ShiftStatus, StaffProfile
from apps.staff.services import (
    StaffError,
    approve_leave,
    check_in,
    create_shift,
    deactivate_staff,
    invite_staff,
    request_leave,
)

pytestmark = pytest.mark.django_db


def _clinic_admin():
    clinic = Clinic.objects.create(name="Staff C", code="STFC1", timezone="Asia/Kolkata")
    admin = User.objects.create_user(email="admin.stf@example.com", password="x", full_name="Admin")
    ClinicMembership.objects.create(user=admin, clinic=clinic, role=Role.CLINIC_ADMIN)
    with transaction.atomic():
        set_clinic_context(clinic.id)
        StaffProfile.objects.create(clinic=clinic, user=admin, created_by=admin, employee_code="A1")
    return clinic, admin


def test_last_admin_cannot_deactivate():
    clinic, admin = _clinic_admin()
    with transaction.atomic():
        set_clinic_context(clinic.id)
        with pytest.raises(StaffError, match="last clinic admin"):
            deactivate_staff(clinic=clinic, actor=admin, user_id=admin.id)


def test_deactivate_flushes_session():
    clinic, admin = _clinic_admin()
    with transaction.atomic():
        set_clinic_context(clinic.id)
        nurse = invite_staff(
            clinic=clinic,
            actor=admin,
            email="nurse.stf@example.com",
            full_name="Nurse",
            role=Role.NURSE,
            password="Pass-12345!",
            employee_code="N1",
        )
    store = SessionStore()
    store["_auth_user_id"] = str(nurse.user_id)
    store.create()
    session_key = store.session_key
    with transaction.atomic():
        set_clinic_context(clinic.id)
        deactivate_staff(clinic=clinic, actor=admin, user_id=nurse.user_id)
    assert not SessionStore(session_key=session_key).exists(session_key)
    client = APIClient()
    client.cookies["sessionid"] = session_key
    resp = client.get("/api/me/", HTTP_X_CLINIC_ID=str(clinic.id))
    assert resp.status_code in (401, 403)


def test_overlapping_shifts_blocked():
    clinic, admin = _clinic_admin()
    with transaction.atomic():
        set_clinic_context(clinic.id)
        nurse = invite_staff(
            clinic=clinic,
            actor=admin,
            email="n2.stf@example.com",
            full_name="N2",
            role=Role.NURSE,
            password="Pass-12345!",
            employee_code="N2",
        )
        start = timezone.now() + timedelta(days=1)
        create_shift(
            clinic=clinic,
            actor=admin,
            staff_id=nurse.id,
            starts_at=start,
            ends_at=start + timedelta(hours=4),
        )
        with pytest.raises(StaffError, match="overlap"):
            create_shift(
                clinic=clinic,
                actor=admin,
                staff_id=nurse.id,
                starts_at=start + timedelta(hours=2),
                ends_at=start + timedelta(hours=6),
            )


def test_leave_approve_reports_conflicts_not_cancel():
    clinic, admin = _clinic_admin()
    with transaction.atomic():
        set_clinic_context(clinic.id)
        doc_u = User.objects.create_user(email="doc.stf@example.com", password="x", full_name="Doc")
        ClinicMembership.objects.create(user=doc_u, clinic=clinic, role=Role.DOCTOR)
        doctor = DoctorProfile.objects.create(clinic=clinic, user=doc_u, created_by=admin)
        staff = StaffProfile.objects.create(
            clinic=clinic, user=doc_u, created_by=admin, employee_code="D1"
        )
        recv = User.objects.create_user(email="r.stf@example.com", password="x", full_name="R")
        ClinicMembership.objects.create(user=recv, clinic=clinic, role=Role.RECEPTIONIST)
        patient = create_patient(
            clinic=clinic, actor=recv, full_name="P", phone="+919900000001"
        )
        start = timezone.now() + timedelta(days=3)
        appt = book_appointment(
            clinic=clinic,
            actor=recv,
            patient=patient,
            doctor=doctor,
            starts_at=start,
            ends_at=start + timedelta(minutes=15),
            clinic_roles=frozenset({Role.RECEPTIONIST}),
        )
        leave = request_leave(
            clinic=clinic,
            actor=doc_u,
            staff_id=staff.id,
            leave_type=LeaveType.CASUAL,
            starts_on=start.date(),
            ends_on=start.date(),
        )
        leave, conflicts = approve_leave(clinic=clinic, actor=admin, leave_id=leave.id)
        assert leave.status == LeaveStatus.APPROVED
        assert str(appt.id) in conflicts
        appt.refresh_from_db()
        assert appt.status == "scheduled"
        assert DoctorAvailabilityException.objects.filter(
            clinic=clinic, doctor=doctor, date=start.date()
        ).exists()


def test_own_attendance_and_audit():
    clinic, admin = _clinic_admin()
    with transaction.atomic():
        set_clinic_context(clinic.id)
        nurse = invite_staff(
            clinic=clinic,
            actor=admin,
            email="n3.stf@example.com",
            full_name="N3",
            role=Role.NURSE,
            password="Pass-12345!",
            employee_code="N3",
        )
        check_in(clinic=clinic, actor=nurse.user)
    assert AuditEvent.objects.filter(action="staff.check_in", clinic=clinic).exists()


def test_staff_api_cross_clinic_isolation():
    clinic, admin = _clinic_admin()
    other = Clinic.objects.create(name="Other", code="STFO2", timezone="Asia/Kolkata")
    client = APIClient()
    client.force_login(admin)
    client.credentials(HTTP_X_CLINIC_ID=str(other.id))
    resp = client.get("/api/staff/")
    assert resp.status_code == 403
