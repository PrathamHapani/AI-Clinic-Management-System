from __future__ import annotations

import secrets

import pyotp
from django.contrib.auth.hashers import check_password, make_password
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import TwoFactorDevice, User
from apps.notifications.services import send_console_notification

PENDING_2FA_SESSION_KEY = "pending_2fa_user_id"
ISSUER = "AI Clinic"
RECOVERY_CODE_COUNT = 8


def user_requires_2fa(user: User) -> bool:
    try:
        device = user.two_factor
    except TwoFactorDevice.DoesNotExist:
        return False
    return bool(device.is_confirmed)


def begin_setup(*, user: User) -> dict:
    secret = pyotp.random_base32()
    device, _ = TwoFactorDevice.objects.update_or_create(
        user=user,
        defaults={
            "secret": secret,
            "is_confirmed": False,
            "recovery_code_hashes": [],
            "confirmed_at": None,
        },
    )
    totp = pyotp.TOTP(device.secret)
    provisioning_uri = totp.provisioning_uri(
        name=user.email or user.phone or str(user.id),
        issuer_name=ISSUER,
    )
    send_console_notification(
        channel="console",
        recipient=user.email or user.phone or str(user.id),
        subject="2FA setup started",
        body="Scan the authenticator QR / URI from the API response. Code not logged.",
    )
    return {"secret": device.secret, "provisioning_uri": provisioning_uri}


def _generate_recovery_codes() -> list[str]:
    return [secrets.token_hex(4) for _ in range(RECOVERY_CODE_COUNT)]


@transaction.atomic
def confirm_setup(*, user: User, code: str) -> list[str]:
    device = TwoFactorDevice.objects.select_for_update().get(user=user)
    if not pyotp.TOTP(device.secret).verify(code, valid_window=1):
        raise ValueError("Invalid authenticator code.")
    plain_codes = _generate_recovery_codes()
    device.recovery_code_hashes = [make_password(c) for c in plain_codes]
    device.is_confirmed = True
    device.confirmed_at = timezone.now()
    device.save(
        update_fields=[
            "recovery_code_hashes",
            "is_confirmed",
            "confirmed_at",
            "updated_at",
        ]
    )
    return plain_codes


def verify_totp(*, user: User, code: str) -> bool:
    device = TwoFactorDevice.objects.filter(user=user, is_confirmed=True).first()
    if device is None:
        return False
    return bool(pyotp.TOTP(device.secret).verify(code, valid_window=1))


@transaction.atomic
def verify_recovery_code(*, user: User, code: str) -> bool:
    device = TwoFactorDevice.objects.select_for_update().filter(
        user=user, is_confirmed=True
    ).first()
    if device is None:
        return False
    remaining = []
    matched = False
    for hashed in device.recovery_code_hashes:
        if not matched and check_password(code, hashed):
            matched = True
            continue
        remaining.append(hashed)
    if matched:
        device.recovery_code_hashes = remaining
        device.save(update_fields=["recovery_code_hashes", "updated_at"])
    return matched


def set_pending_2fa(request, user: User) -> None:
    request.session[PENDING_2FA_SESSION_KEY] = str(user.id)
    request.session.save()


def clear_pending_2fa(request) -> None:
    request.session.pop(PENDING_2FA_SESSION_KEY, None)


def pending_2fa_user(request) -> User | None:
    user_id = request.session.get(PENDING_2FA_SESSION_KEY)
    if not user_id:
        return None
    return User.objects.filter(id=user_id, is_active=True).first()
