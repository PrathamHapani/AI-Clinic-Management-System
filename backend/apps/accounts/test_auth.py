import pytest
from django.test import Client

from apps.accounts.models import LoginThrottle, User
from apps.accounts.services import GENERIC_AUTH_ERROR, MAX_FAILURES

pytestmark = pytest.mark.django_db


@pytest.fixture
def user():
    return User.objects.create_user(
        email="staff@example.com", password="Correct-Horse-1!", full_name="Staff"
    )


@pytest.fixture
def phone_user():
    return User.objects.create_user(
        phone="+919876543210", password="Correct-Horse-1!", full_name="Phone Staff"
    )


def _csrf_client():
    client = Client(enforce_csrf_checks=True)
    client.get("/api/auth/csrf/")
    return client


def _csrf_header(client):
    return {"HTTP_X_CSRFTOKEN": client.cookies["csrftoken"].value}


def test_csrf_endpoint_sets_cookie(client):
    response = client.get("/api/auth/csrf/")
    assert response.status_code == 200
    assert "csrfToken" in response.json()
    assert "csrftoken" in response.cookies


def test_login_requires_csrf(user):
    client = Client(enforce_csrf_checks=True)
    response = client.post(
        "/api/auth/login/",
        data={"login": "staff@example.com", "password": "Correct-Horse-1!"},
        content_type="application/json",
    )
    assert response.status_code == 403


def test_login_email_success(user):
    client = _csrf_client()
    response = client.post(
        "/api/auth/login/",
        data={"login": "staff@example.com", "password": "Correct-Horse-1!"},
        content_type="application/json",
        **_csrf_header(client),
    )
    assert response.status_code == 200
    me = client.get("/api/me/")
    assert me.status_code == 200
    assert me.json()["user"]["email"] == "staff@example.com"


def test_login_phone_success(phone_user):
    client = _csrf_client()
    response = client.post(
        "/api/auth/login/",
        data={"login": "+919876543210", "password": "Correct-Horse-1!"},
        content_type="application/json",
        **_csrf_header(client),
    )
    assert response.status_code == 200


def test_wrong_password_generic_error(user):
    client = _csrf_client()
    response = client.post(
        "/api/auth/login/",
        data={"login": "staff@example.com", "password": "wrong"},
        content_type="application/json",
        **_csrf_header(client),
    )
    assert response.status_code == 400
    assert response.json()["detail"] == GENERIC_AUTH_ERROR


def test_unknown_account_same_error():
    client = _csrf_client()
    response = client.post(
        "/api/auth/login/",
        data={"login": "missing@example.com", "password": "whatever"},
        content_type="application/json",
        **_csrf_header(client),
    )
    assert response.status_code == 400
    assert response.json()["detail"] == GENERIC_AUTH_ERROR


def test_lockout_after_repeated_failures(user):
    client = _csrf_client()
    for _ in range(MAX_FAILURES):
        client.post(
            "/api/auth/login/",
            data={"login": "staff@example.com", "password": "wrong"},
            content_type="application/json",
            **_csrf_header(client),
        )
    # Even correct password is rejected while locked
    response = client.post(
        "/api/auth/login/",
        data={"login": "staff@example.com", "password": "Correct-Horse-1!"},
        content_type="application/json",
        **_csrf_header(client),
    )
    assert response.status_code == 400
    assert response.json()["detail"] == GENERIC_AUTH_ERROR
    assert LoginThrottle.objects.filter(key__startswith="staff@example.com|").exists()


def test_logout_ends_session(user):
    client = _csrf_client()
    client.post(
        "/api/auth/login/",
        data={"login": "staff@example.com", "password": "Correct-Horse-1!"},
        content_type="application/json",
        **_csrf_header(client),
    )
    response = client.post(
        "/api/auth/logout/",
        content_type="application/json",
        **_csrf_header(client),
    )
    assert response.status_code == 200
    assert client.get("/api/me/").status_code in (401, 403)


def test_change_password(user):
    client = _csrf_client()
    client.post(
        "/api/auth/login/",
        data={"login": "staff@example.com", "password": "Correct-Horse-1!"},
        content_type="application/json",
        **_csrf_header(client),
    )
    response = client.post(
        "/api/auth/change-password/",
        data={
            "current_password": "Correct-Horse-1!",
            "new_password": "New-Correct-Horse-2!",
        },
        content_type="application/json",
        **_csrf_header(client),
    )
    assert response.status_code == 200
    user.refresh_from_db()
    assert user.check_password("New-Correct-Horse-2!")
