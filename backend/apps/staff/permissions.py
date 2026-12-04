from __future__ import annotations

from rest_framework.permissions import SAFE_METHODS, BasePermission

from apps.core.permissions import IsClinicMember
from apps.core.services import has_permission


class StaffManagePermission(BasePermission):
    message = "Clinic admin staff management required."

    def has_permission(self, request, view):
        if not IsClinicMember().has_permission(request, view):
            return False
        return has_permission(
            user=request.user,
            clinic=request.clinic,
            clinic_roles=getattr(request, "clinic_roles", frozenset()),
            code="staff.manage",
        )


class StaffSelfOrManagePermission(BasePermission):
    """Read/own write for staff.view_own; manage for admins."""

    message = "Staff access required."

    def has_permission(self, request, view):
        if not IsClinicMember().has_permission(request, view):
            return False
        roles = getattr(request, "clinic_roles", frozenset())
        if has_permission(
            user=request.user, clinic=request.clinic, clinic_roles=roles, code="staff.manage"
        ):
            return True
        if request.method in SAFE_METHODS or getattr(view, "allow_own_write", False):
            return has_permission(
                user=request.user,
                clinic=request.clinic,
                clinic_roles=roles,
                code="staff.view_own",
            )
        return False
