from contextlib import contextmanager

import pytest
from django.db import connection
from django.test import Client

from apps.accounts.models import User
from apps.audit.models import AuditEvent
from apps.clinics.models import Clinic, ClinicMembership, Role
from apps.core.db import set_clinic_context
from apps.patients.models import Patient
from apps.patients.services import create_patient

pytestmark = pytest.mark.django_db


@contextmanager
def as_app_role():
    with connection.cursor() as cursor:
        cursor.execute("SET ROLE clinic")
    try:
        yield
    finally:
        with connection.cursor() as cursor:
            cursor.execute("RESET ROLE")


@pytest.fixture
def clinic_a():
    return Clinic.objects.create(name="Alpha Clinic", code="ALPH")


@pytest.fixture
def clinic_b():
    return Clinic.objects.create(name="Beta Clinic", code="BETA")


@pytest.fixture
def receptionist(clinic_a):
    user = User.objects.create_user(
        email="recv@example.com", password="Correct-Horse-1!", full_name="Recv"
    )
    ClinicMembership.objects.create(
        user=user, clinic=clinic_a, role=Role.RECEPTIONIST
    )
    return user


@pytest.fixture
def nurse(clinic_a):
    user = User.objects.create_user(
        email="nurse@example.com", password="Correct-Horse-1!", full_name="Nurse"
    )
    ClinicMembership.objects.create(user=user, clinic=clinic_a, role=Role.NURSE)
    return user


@pytest.fixture
def pharmacist(clinic_a):
    user = User.objects.create_user(
        email="rx@example.com", password="Correct-Horse-1!", full_name="Rx"
    )
    ClinicMembership.objects.create(
        user=user, clinic=clinic_a, role=Role.PHARMACIST
    )
    return user


def _csrf_client():
    client = Client(enforce_csrf_checks=True)
    client.get("/api/auth/csrf/")
    return client


def _csrf(client):
    return {"HTTP_X_CSRFTOKEN": client.cookies["csrftoken"].value}


def _login(client, email, password="Correct-Horse-1!"):
    return client.post(
        "/api/auth/login/",
        data={"login": email, "password": password},
        content_type="application/json",
        **_csrf(client),
    )


def test_receptionist_can_create_and_list(receptionist, clinic_a):
    client = _csrf_client()
    assert _login(client, "recv@example.com").status_code == 200
    headers = {**_csrf(client), "HTTP_X_CLINIC_ID": str(clinic_a.id)}

    create = client.post(
        "/api/patients/",
        data={
            "full_name": "Demo Patient A",
            "phone": "+919811111111",
            "sex": "female",
        },
        content_type="application/json",
        **headers,
    )
    assert create.status_code == 201
    body = create.json()
    assert body["mrn"].startswith("ALPH-")
    assert body["full_name"] == "Demo Patient A"
    assert "address_line" in body

    listed = client.get("/api/patients/", **headers)
    assert listed.status_code == 200
    payload = listed.json()
    results = payload["results"] if isinstance(payload, dict) and "results" in payload else payload
    assert len(results) == 1
    assert AuditEvent.objects.filter(action="patient.create").exists()


def test_nurse_gets_limited_fields_and_cannot_create(nurse, clinic_a, receptionist):
    set_clinic_context(clinic_a.id)
    patient = create_patient(
        clinic=clinic_a,
        actor=receptionist,
        full_name="Limited View Patient",
        phone="+919822222222",
        address_line="12 Demo Street",
        city="Ahmedabad",
    )

    client = _csrf_client()
    assert _login(client, "nurse@example.com").status_code == 200
    headers = {**_csrf(client), "HTTP_X_CLINIC_ID": str(clinic_a.id)}

    denied = client.post(
        "/api/patients/",
        data={"full_name": "Should Fail", "phone": "+919833333333"},
        content_type="application/json",
        **headers,
    )
    assert denied.status_code == 403

    detail = client.get(f"/api/patients/{patient.id}/", **headers)
    assert detail.status_code == 200
    data = detail.json()
    assert data["full_name"] == "Limited View Patient"
    assert "address_line" not in data
    assert "emergency_contact_name" not in data
    assert AuditEvent.objects.filter(
        action="patient_record.read", entity_id=str(patient.id)
    ).exists()


def test_pharmacist_can_view_limited_not_manage(pharmacist, clinic_a, receptionist):
    set_clinic_context(clinic_a.id)
    create_patient(
        clinic=clinic_a,
        actor=receptionist,
        full_name="Pharmacy View Patient",
        phone="+919844444444",
    )
    client = _csrf_client()
    _login(client, "rx@example.com")
    headers = {**_csrf(client), "HTTP_X_CLINIC_ID": str(clinic_a.id)}
    assert client.get("/api/patients/", **headers).status_code == 200
    assert (
        client.post(
            "/api/patients/",
            data={"full_name": "No", "phone": "+919855555555"},
            content_type="application/json",
            **headers,
        ).status_code
        == 403
    )


def test_cross_clinic_patient_invisible(
    receptionist, clinic_a, clinic_b
):
    other = User.objects.create_user(
        email="recv-b@example.com", password="Correct-Horse-1!", full_name="Recv B"
    )
    ClinicMembership.objects.create(
        user=other, clinic=clinic_b, role=Role.RECEPTIONIST
    )

    client_a = _csrf_client()
    _login(client_a, "recv@example.com")
    headers_a = {**_csrf(client_a), "HTTP_X_CLINIC_ID": str(clinic_a.id)}
    created = client_a.post(
        "/api/patients/",
        data={"full_name": "Only In Alpha", "phone": "+919866666666"},
        content_type="application/json",
        **headers_a,
    )
    assert created.status_code == 201
    patient_id = created.json()["id"]

    client_b = _csrf_client()
    _login(client_b, "recv-b@example.com")
    headers_b = {**_csrf(client_b), "HTTP_X_CLINIC_ID": str(clinic_b.id)}
    listed_b = client_b.get("/api/patients/", **headers_b).json()
    results_b = listed_b["results"] if isinstance(listed_b, dict) and "results" in listed_b else listed_b
    assert results_b == []
    assert (
        client_b.get(f"/api/patients/{patient_id}/", **headers_b).status_code == 404
    )


def test_rls_hides_other_clinic_rows(receptionist, clinic_a, clinic_b):
    set_clinic_context(clinic_a.id)
    create_patient(
        clinic=clinic_a,
        actor=receptionist,
        full_name="Alpha Only",
        phone="+919877777777",
    )
    with as_app_role():
        set_clinic_context(clinic_b.id)
        assert Patient.objects.count() == 0
        set_clinic_context(clinic_a.id)
        assert Patient.objects.count() == 1


def test_platform_admin_denied_without_emergency(clinic_a, receptionist):
    admin = User.objects.create_user(
        email="root@example.com",
        password="Correct-Horse-1!",
        full_name="Root",
        is_platform_admin=True,
        is_staff=True,
    )
    set_clinic_context(clinic_a.id)
    create_patient(
        clinic=clinic_a,
        actor=receptionist,
        full_name="Hidden From Platform",
        phone="+919888888888",
    )

    client = _csrf_client()
    _login(client, "root@example.com")
    # No membership → middleware leaves clinic None → deny
    headers = {**_csrf(client), "HTTP_X_CLINIC_ID": str(clinic_a.id)}
    assert client.get("/api/patients/", **headers).status_code == 403
