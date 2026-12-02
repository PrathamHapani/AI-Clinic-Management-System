from __future__ import annotations

import uuid
from collections import defaultdict

from apps.clinics.models import ClinicMembership


def active_memberships_for_clinic(*, user, clinic_id: uuid.UUID):
    """
    Active memberships for this user in an active clinic.
    Returns a queryset; empty means "ignore the header".
    """
    return ClinicMembership.objects.select_related("clinic").filter(
        user=user,
        clinic_id=clinic_id,
        clinic__is_active=True,
        is_active=True,
    )


def active_memberships_for_user(*, user):
    """All active memberships in active clinics for this user."""
    return (
        ClinicMembership.objects.select_related("clinic")
        .filter(user=user, is_active=True, clinic__is_active=True)
        .order_by("clinic__name", "role")
    )


def clinics_with_roles_for_user(*, user):
    """
    Group memberships into [{clinic fields..., roles: [...]}].
    Used by GET /api/me/.
    """
    grouped = defaultdict(lambda: {"roles": []})
    for m in active_memberships_for_user(user=user):
        entry = grouped[m.clinic_id]
        if "id" not in entry:
            entry.update(
                {
                    "id": str(m.clinic_id),
                    "name": m.clinic.name,
                    "code": m.clinic.code,
                    "timezone": m.clinic.timezone,
                    "ai_enabled": m.clinic.ai_enabled,
                }
            )
        entry["roles"].append(m.role)
    return list(grouped.values())
