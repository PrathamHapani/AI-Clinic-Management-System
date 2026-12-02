import pytest
from django.db import connection, transaction

from apps.accounts.models import User
from apps.audit.models import AuditEvent
from apps.audit.services import log_event, log_patient_record_read
from apps.clinics.models import Clinic

pytestmark = pytest.mark.django_db


@pytest.fixture
def user():
    return User.objects.create_user(
        email="audit@example.com", password="x", full_name="Auditor"
    )


@pytest.fixture
def clinic():
    return Clinic.objects.create(name="Audit Clinic", code="AUD")


def test_log_event_creates_row(user, clinic):
    event = log_event(
        action="auth.login",
        actor=user,
        clinic=clinic,
        ip="127.0.0.1",
        metadata={"login_method": "email"},
    )
    assert AuditEvent.objects.count() == 1
    assert event.action == "auth.login"
    assert event.metadata["login_method"] == "email"


def test_log_event_scrubs_secrets(user):
    event = log_event(
        action="auth.login_failed",
        actor=user,
        metadata={"password": "secret", "reason": "bad_password"},
    )
    assert "password" not in event.metadata
    assert event.metadata["reason"] == "bad_password"


def test_orm_blocks_update_and_delete(user):
    event = log_event(action="auth.logout", actor=user)
    with pytest.raises(RuntimeError):
        event.action = "tampered"
        event.save()
    with pytest.raises(RuntimeError):
        event.delete()


def test_patient_record_read_helper(user, clinic):
    event = log_patient_record_read(
        actor=user,
        clinic=clinic,
        entity_type="patient",
        entity_id="demo-1",
    )
    assert event.action == "patient_record.read"


def test_db_trigger_blocks_update(user):
    event = log_event(action="auth.login", actor=user)
    with pytest.raises(Exception):
        with connection.cursor() as cursor:
            cursor.execute(
                "UPDATE audit_auditevent SET action = %s WHERE id = %s",
                ["tampered", str(event.id)],
            )


def test_login_writes_audit(client, user):
    client.get("/api/auth/csrf/")
    token = client.cookies["csrftoken"].value
    client.post(
        "/api/auth/login/",
        data={"login": "audit@example.com", "password": "x"},
        content_type="application/json",
        HTTP_X_CSRFTOKEN=token,
    )
    assert AuditEvent.objects.filter(action="auth.login").exists()
