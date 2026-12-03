from __future__ import annotations

from rest_framework.permissions import SAFE_METHODS, BasePermission

from apps.core.permissions import IsClinicMember
from apps.core.services import has_permission
from apps.clinics.models import Role

_READ = frozenset(
    {"appointments.manage", "appointments.view_limited", "appointments.view_own"}
)
_MANAGE = frozenset({"appointments.manage"})


class AppointmentAccessPermission(BasePermission):
    message = "You do not have appointment access for this clinic."

    def has_permission(self, request, view):
        if not IsClinicMember().has_permission(request, view):
            return False
        action = getattr(view, "appointment_action", None)
        roles = getattr(request, "clinic_roles", frozenset())
        # Nurse limited: check-in + view only
        if Role.NURSE in roles and not (
            has_permission(
                user=request.user,
                clinic=request.clinic,
                clinic_roles=roles,
                code="appointments.manage",
            )
        ):
            if request.method in SAFE_METHODS:
                return True
            if action == "check_in":
                return True
            return False

        codes = _READ if request.method in SAFE_METHODS else _MANAGE
        if action in {"check_in"} and request.method not in SAFE_METHODS:
            codes = _READ  # limited may check in via view_limited path above
        return any(
            has_permission(
                user=request.user,
                clinic=request.clinic,
                clinic_roles=roles,
                code=code,
            )
            for code in codes
        )
