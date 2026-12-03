from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from django.db import connection, transaction
from django.test import Client
from django.utils import timezone

from apps.accounts.models import User
from apps.appointments.models import Appointment, AppointmentStatus
from apps.appointments.services import (
    AppointmentError,
    book_appointment,
    cancel_appointment,
    check_in_appointment,
    complete_appointment,
    start_consultation,
)
from apps.clinics.models import Clinic, ClinicMembership, Role
from apps.core.db import set_clinic_context
from apps.doctors.models import DoctorAvailability, DoctorAvailabilityException, DoctorProfile
from apps.patients.services import create_patient

pytestmark = pytest.mark.django_db


@pytest.fixture
def clinic():
    return Clinic.objects.create(name="Appt Clinic", code="APT1", timezone="Asia/Kolkata")


@pytest.fixture
def receptionist(clinic):
    u = User.objects.create_user(
        email="recv.apt@example.com", password="Correct-Horse-1!", full_name="Recv"
    )
    ClinicMembership.objects.create(user=u, clinic=clinic, role=Role.RECEPTIONIST)
    return u


@pytest.fixture
def nurse(clinic):
    u = User.objects.create_user(
        email="nurse.apt@example.com", password="Correct-Horse-1!", full_name="Nurse"
    )
    ClinicMembership.objects.create(user=u, clinic=clinic, role=Role.NURSE)
    return u


@pytest.fixture
def doctor_user(clinic):
    u = User.objects.create_user(
        email="doc.apt@example.com", password="Correct-Horse-1!", full_name="Doc"
    )
    ClinicMembership.objects.create(user=u, clinic=clinic, role=Role.DOCTOR)
    return u


@pytest.fixture
def doctor(clinic, doctor_user):
    with transaction.atomic():
        set_clinic_context(clinic.id)
        return DoctorProfile.objects.create(
            clinic=clinic, user=doctor_user, created_by=doctor_user, specialty="GP"
        )


@pytest.fixture
def patient(clinic, receptionist):
    with transaction.atomic():
        set_clinic_context(clinic.id)
        return create_patient(
            clinic=clinic,
            actor=receptionist,
            full_name="Demo Appt Patient",
            phone="+919900000001",
        )


def _slot(clinic, hour=10, minutes=15):
    tz = ZoneInfo(clinic.timezone)
    start = datetime.now(tz).replace(hour=hour, minute=0, second=0, microsecond=0) + timedelta(
        days=1
    )
    return start, start + timedelta(minutes=minutes)


def test_adjacent_slots_allowed(clinic, receptionist, doctor, patient):
    set_clinic_context(clinic.id)
    start, end = _slot(clinic)
    a1 = book_appointment(
        clinic=clinic,
        actor=receptionist,
        patient=patient,
        doctor=doctor,
        starts_at=start,
        ends_at=end,
        clinic_roles=frozenset({Role.RECEPTIONIST}),
    )
    a2 = book_appointment(
        clinic=clinic,
        actor=receptionist,
        patient=patient,
        doctor=doctor,
        starts_at=end,
        ends_at=end + timedelta(minutes=15),
        clinic_roles=frozenset({Role.RECEPTIONIST}),
    )
    assert a1.token_no == 1
    assert a2.token_no == 2


def test_overlap_blocked(clinic, receptionist, doctor, patient):
    set_clinic_context(clinic.id)
    start, end = _slot(clinic)
    book_appointment(
        clinic=clinic,
        actor=receptionist,
        patient=patient,
        doctor=doctor,
        starts_at=start,
        ends_at=end,
        clinic_roles=frozenset({Role.RECEPTIONIST}),
    )
    with pytest.raises(AppointmentError):
        book_appointment(
            clinic=clinic,
            actor=receptionist,
            patient=patient,
            doctor=doctor,
            starts_at=start + timedelta(minutes=5),
            ends_at=end + timedelta(minutes=5),
            clinic_roles=frozenset({Role.RECEPTIONIST}),
        )


def test_cancel_frees_slot(clinic, receptionist, doctor, patient):
    set_clinic_context(clinic.id)
    start, end = _slot(clinic)
    appt = book_appointment(
        clinic=clinic,
        actor=receptionist,
        patient=patient,
        doctor=doctor,
        starts_at=start,
        ends_at=end,
        clinic_roles=frozenset({Role.RECEPTIONIST}),
    )
    cancel_appointment(
        clinic=clinic, actor=receptionist, appointment_id=appt.id
    )
    again = book_appointment(
        clinic=clinic,
        actor=receptionist,
        patient=patient,
        doctor=doctor,
        starts_at=start,
        ends_at=end,
        clinic_roles=frozenset({Role.RECEPTIONIST}),
    )
    assert again.status == AppointmentStatus.SCHEDULED


def test_status_transitions(clinic, receptionist, doctor, patient):
    set_clinic_context(clinic.id)
    start, end = _slot(clinic, hour=11)
    appt = book_appointment(
        clinic=clinic,
        actor=receptionist,
        patient=patient,
        doctor=doctor,
        starts_at=start,
        ends_at=end,
        clinic_roles=frozenset({Role.RECEPTIONIST}),
    )
    check_in_appointment(clinic=clinic, actor=receptionist, appointment_id=appt.id)
    start_consultation(clinic=clinic, actor=receptionist, appointment_id=appt.id)
    complete_appointment(clinic=clinic, actor=receptionist, appointment_id=appt.id)
    appt.refresh_from_db()
    assert appt.status == AppointmentStatus.COMPLETED
    with pytest.raises(AppointmentError):
        cancel_appointment(clinic=clinic, actor=receptionist, appointment_id=appt.id)


def test_exception_blocks_slots(clinic, receptionist, doctor, patient):
    set_clinic_context(clinic.id)
    start, end = _slot(clinic, hour=12)
    day = start.date()
    DoctorAvailability.objects.create(
        clinic=clinic,
        created_by=receptionist,
        doctor=doctor,
        weekday=day.weekday(),
        start_time=start.time().replace(hour=9),
        end_time=start.time().replace(hour=17),
        slot_minutes=15,
    )
    DoctorAvailabilityException.objects.create(
        clinic=clinic,
        created_by=receptionist,
        doctor=doctor,
        date=day,
        reason="leave",
    )
    from apps.appointments.selectors import available_slots

    assert available_slots(clinic=clinic, doctor=doctor, on_date=day) == []


@pytest.mark.django_db(transaction=True)
def test_concurrent_double_booking(clinic, receptionist, doctor, patient):
    start, end = _slot(clinic, hour=14)

    def attempt():
        connection.close()
        try:
            with transaction.atomic():
                set_clinic_context(clinic.id)
                return book_appointment(
                    clinic=clinic,
                    actor=receptionist,
                    patient=patient,
                    doctor=doctor,
                    starts_at=start,
                    ends_at=end,
                    clinic_roles=frozenset({Role.RECEPTIONIST}),
                )
        except AppointmentError:
            return None
        except Exception:
            return None

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: attempt(), range(2)))
    successes = [r for r in results if r is not None]
    assert len(successes) == 1
    assert Appointment.objects.filter(clinic=clinic, starts_at=start).count() == 1


def _csrf_client():
    c = Client(enforce_csrf_checks=True)
    c.get("/api/auth/csrf/")
    return c


def _csrf(c):
    return {"HTTP_X_CSRFTOKEN": c.cookies["csrftoken"].value}


def test_nurse_cannot_create_can_check_in(clinic, receptionist, nurse, doctor, patient):
    set_clinic_context(clinic.id)
    start, end = _slot(clinic, hour=15)
    appt = book_appointment(
        clinic=clinic,
        actor=receptionist,
        patient=patient,
        doctor=doctor,
        starts_at=start,
        ends_at=end,
        clinic_roles=frozenset({Role.RECEPTIONIST}),
    )
    client = _csrf_client()
    client.post(
        "/api/auth/login/",
        data={"login": "nurse.apt@example.com", "password": "Correct-Horse-1!"},
        content_type="application/json",
        **_csrf(client),
    )
    headers = {**_csrf(client), "HTTP_X_CLINIC_ID": str(clinic.id)}
    denied = client.post(
        "/api/appointments/",
        data={
            "patient_id": str(patient.id),
            "doctor_id": str(doctor.id),
            "starts_at": (start + timedelta(hours=1)).isoformat(),
            "ends_at": (end + timedelta(hours=1)).isoformat(),
        },
        content_type="application/json",
        **headers,
    )
    assert denied.status_code == 403
    ok = client.post(f"/api/appointments/{appt.id}/check-in/", **headers)
    assert ok.status_code == 200
    assert ok.json()["status"] == AppointmentStatus.CHECKED_IN
