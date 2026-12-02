from __future__ import annotations

from datetime import timedelta

from django.utils import timezone

from apps.audit.services import log_event
from apps.core.models import EmergencyAccessGrant
from apps.core.permission_matrix import PATIENT_DATA_CODES, permissions_for_roles, user_permission_roles


def grant_emergency_access(*, actor, target_user, clinic, reason: str, hours: int = 2):
    if not reason or not reason.strip():
        raise ValueError("Emergency access requires a reason.")
    if hours <= 0 or hours > 24:
        raise ValueError("Emergency access hours must be between 1 and 24.")
    grant = EmergencyAccessGrant.objects.create(
        user=target_user,
        clinic=clinic,
        reason=reason.strip(),
        expires_at=timezone.now() + timedelta(hours=hours),
    )
    log_event(
        action="emergency_access.granted",
        actor=actor,
        clinic=clinic,
        entity_type="emergency_access",
        entity_id=str(grant.id),
        metadata={
            "reason": reason.strip(),
            "hours": hours,
            "target_user_id": str(target_user.id),
        },
    )
    return grant


def active_emergency_access(*, user, clinic) -> EmergencyAccessGrant | None:
    if clinic is None:
        return None
    now = timezone.now()
    return (
        EmergencyAccessGrant.objects.filter(
            user=user,
            clinic=clinic,
            revoked_at__isnull=True,
            expires_at__gt=now,
        )
        .order_by("-expires_at")
        .first()
    )


def has_permission(*, user, clinic, clinic_roles, code: str) -> bool:
    roles = user_permission_roles(user=user, clinic_roles=clinic_roles)
    granted = permissions_for_roles(roles)

    if code in granted:
        # Platform admin still blocked from patient data unless emergency grant.
        if (
            getattr(user, "is_platform_admin", False)
            and code in PATIENT_DATA_CODES
            and code not in permissions_for_roles(clinic_roles or ())
        ):
            return active_emergency_access(user=user, clinic=clinic) is not None
        return True

    if code in PATIENT_DATA_CODES and active_emergency_access(user=user, clinic=clinic):
        return True
    return False
