from __future__ import annotations

from datetime import timedelta

from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import LoginThrottle, User
from apps.accounts.two_factor import set_pending_2fa, user_requires_2fa
from apps.audit.services import log_event

GENERIC_AUTH_ERROR = "Invalid credentials."
MAX_FAILURES = 5
LOCK_MINUTES = 15
AUTH_BACKEND = "django.contrib.auth.backends.ModelBackend"
TWO_FACTOR_REQUIRED = "2fa_required"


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


def login_user(*, request, login_value: str, password: str) -> tuple[str, str | None]:
    """
    Returns (status, error_or_none).
    status is "ok", "2fa_required", or "error".
    """
    ip = client_ip(request)
    if is_locked(login_value=login_value, ip=ip):
        log_event(
            action="auth.login_failed",
            ip=ip,
            metadata={"reason": "locked"},
        )
        return "error", GENERIC_AUTH_ERROR

    user = find_user_by_login(login_value)
    if user is None:
        register_failed_login(login_value=login_value, ip=ip)
        log_event(
            action="auth.login_failed",
            ip=ip,
            metadata={"reason": "unknown_user"},
        )
        return "error", GENERIC_AUTH_ERROR

    if user.email and normalize_login(login_value) == user.email:
        authed = authenticate(request, username=user.email, password=password)
    elif user.check_password(password) and user.is_active:
        authed = user
    else:
        authed = None

    if authed is None:
        register_failed_login(login_value=login_value, ip=ip)
        log_event(
            action="auth.login_failed",
            actor=user,
            ip=ip,
            metadata={"reason": "bad_password"},
        )
        return "error", GENERIC_AUTH_ERROR

    clear_failed_logins(login_value=login_value, ip=ip)
    if user_requires_2fa(authed):
        set_pending_2fa(request, authed)
        log_event(
            action="auth.login_2fa_required",
            actor=authed,
            ip=ip,
        )
        return TWO_FACTOR_REQUIRED, None

    login(request, authed, backend=AUTH_BACKEND)
    log_event(action="auth.login", actor=authed, ip=ip)
    return "ok", None


def complete_login_after_2fa(*, request, user: User) -> None:
    login(request, user, backend=AUTH_BACKEND)
    log_event(action="auth.login", actor=user, ip=client_ip(request), metadata={"via": "2fa"})


def logout_user(*, request) -> None:
    actor = request.user if getattr(request.user, "is_authenticated", False) else None
    ip = client_ip(request)
    logout(request)
    log_event(action="auth.logout", actor=actor, ip=ip)


def change_password(*, request, current_password: str, new_password: str) -> tuple[bool, str | None]:
    user = request.user
    if not user.check_password(current_password):
        return False, "Current password is incorrect."
    user.set_password(new_password)
    user.save(update_fields=["password"])
    update_session_auth_hash(request, user)
    return True, None
