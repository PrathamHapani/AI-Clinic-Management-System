import pyotp
import pytest
from django.test import Client

from apps.accounts.models import User
from apps.accounts.two_factor import begin_setup, confirm_setup

pytestmark = pytest.mark.django_db


@pytest.fixture
def user():
    return User.objects.create_user(
        email="2fa@example.com", password="Correct-Horse-1!", full_name="Two FA"
    )


def _csrf_client():
    client = Client(enforce_csrf_checks=True)
    client.get("/api/auth/csrf/")
    return client


def _csrf_header(client):
    return {"HTTP_X_CSRFTOKEN": client.cookies["csrftoken"].value}


def test_setup_confirm_and_login_with_totp(user):
    client = _csrf_client()
    client.force_login(user)

    setup = client.post("/api/auth/2fa/setup/", **_csrf_header(client))
    assert setup.status_code == 200
    secret = setup.json()["secret"]
    code = pyotp.TOTP(secret).now()

    confirm = client.post(
        "/api/auth/2fa/confirm/",
        data={"code": code},
        content_type="application/json",
        **_csrf_header(client),
    )
    assert confirm.status_code == 200
    recovery_codes = confirm.json()["recovery_codes"]
    assert len(recovery_codes) == 8

    client.logout()
    client = _csrf_client()
    login = client.post(
        "/api/auth/login/",
        data={"login": "2fa@example.com", "password": "Correct-Horse-1!"},
        content_type="application/json",
        **_csrf_header(client),
    )
    assert login.status_code == 200
    assert login.json()["detail"] == "2fa_required"
    assert client.get("/api/me/").status_code in (401, 403)

    verify = client.post(
        "/api/auth/2fa/verify/",
        data={"code": pyotp.TOTP(secret).now()},
        content_type="application/json",
        **_csrf_header(client),
    )
    assert verify.status_code == 200
    assert client.get("/api/me/").status_code == 200


def test_recovery_code_works_once(user):
    begin_setup(user=user)
    device = user.two_factor
    codes = confirm_setup(user=user, code=pyotp.TOTP(device.secret).now())

    client = _csrf_client()
    client.post(
        "/api/auth/login/",
        data={"login": "2fa@example.com", "password": "Correct-Horse-1!"},
        content_type="application/json",
        **_csrf_header(client),
    )
    first = client.post(
        "/api/auth/2fa/verify/",
        data={"code": codes[0], "use_recovery_code": True},
        content_type="application/json",
        **_csrf_header(client),
    )
    assert first.status_code == 200

    client.logout()
    client = _csrf_client()
    client.post(
        "/api/auth/login/",
        data={"login": "2fa@example.com", "password": "Correct-Horse-1!"},
        content_type="application/json",
        **_csrf_header(client),
    )
    second = client.post(
        "/api/auth/2fa/verify/",
        data={"code": codes[0], "use_recovery_code": True},
        content_type="application/json",
        **_csrf_header(client),
    )
    assert second.status_code == 400
