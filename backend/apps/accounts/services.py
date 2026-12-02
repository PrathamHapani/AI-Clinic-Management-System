from __future__ import annotations

from datetime import timedelta

from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import LoginThrottle, User

GENERIC_AUTH_ERROR = "Invalid credentials."
MAX_FAILURES = 5
LOCK_MINUTES = 15
AUTH_BACKEND = "django.contrib.auth.backends.ModelBackend"


def normalize_login(value: str) -> str:
    value = (value or "").strip()
    if "@" in value:
        return value.lower()
    return value


def find_user_by_login(login_value: str) -> User | None:
    key = normalize_login(login_value)
    if not key:
        return None
    if "@" in key:
        return User.objects.filter(email=key, is_active=True).first()
    return User.objects.filter(phone=key, is_active=True).first()


def _throttle_key(login_value: str, ip: str | None) -> str:
    return f"{normalize_login(login_value)}|{ip or 'unknown'}"


def is_locked(*, login_value: str, ip: str | None) -> bool:
    key = _throttle_key(login_value, ip)
    row = LoginThrottle.objects.filter(key=key).first()
    if row is None or row.locked_until is None:
        return False
    return row.locked_until > timezone.now()


@transaction.atomic
def register_failed_login(*, login_value: str, ip: str | None) -> None:
    key = _throttle_key(login_value, ip)
    row, _ = LoginThrottle.objects.select_for_update().get_or_create(key=key)
    row.failed_attempts += 1
    if row.failed_attempts >= MAX_FAILURES:
        row.locked_until = timezone.now() + timedelta(minutes=LOCK_MINUTES)
    row.save(update_fields=["failed_attempts", "locked_until", "updated_at"])


@transaction.atomic
def clear_failed_logins(*, login_value: str, ip: str | None) -> None:
    key = _throttle_key(login_value, ip)
    LoginThrottle.objects.filter(key=key).delete()


def client_ip(request) -> str | None:
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


def login_user(*, request, login_value: str, password: str) -> tuple[bool, str | None]:
    """
    Returns (ok, error_message). error_message is always generic when present.
    """
    ip = client_ip(request)
    if is_locked(login_value=login_value, ip=ip):
        return False, GENERIC_AUTH_ERROR

    user = find_user_by_login(login_value)
    if user is None:
        register_failed_login(login_value=login_value, ip=ip)
        return False, GENERIC_AUTH_ERROR

    if user.email and normalize_login(login_value) == user.email:
        authed = authenticate(request, username=user.email, password=password)
    elif user.check_password(password) and user.is_active:
        authed = user
    else:
        authed = None

    if authed is None:
        register_failed_login(login_value=login_value, ip=ip)
        return False, GENERIC_AUTH_ERROR

    clear_failed_logins(login_value=login_value, ip=ip)
    login(request, authed, backend=AUTH_BACKEND)
    return True, None


def logout_user(*, request) -> None:
    logout(request)


def change_password(*, request, current_password: str, new_password: str) -> tuple[bool, str | None]:
    user = request.user
    if not user.check_password(current_password):
        return False, "Current password is incorrect."
    user.set_password(new_password)
    user.save(update_fields=["password"])
    update_session_auth_hash(request, user)
    return True, None
