from __future__ import annotations

from rest_framework.permissions import SAFE_METHODS, BasePermission

from apps.core.permissions import IsClinicMember
from apps.core.services import has_permission

_READ_CODES = frozenset(
    {"patients.manage", "patients.view_limited", "patients.view_own"}
)
_WRITE_CODES = frozenset({"patients.manage"})


class PatientAccessPermission(BasePermission):
    """
    READ: manage | view_limited | view_own
    WRITE: manage only
    Always requires an active clinic membership (middleware context).
    """

    message = "You do not have patient access for this clinic."

    def has_permission(self, request, view):
        if not IsClinicMember().has_permission(request, view):
            return False
        codes = _READ_CODES if request.method in SAFE_METHODS else _WRITE_CODES
        return any(
            has_permission(
                user=request.user,
                clinic=request.clinic,
                clinic_roles=getattr(request, "clinic_roles", frozenset()),
                code=code,
            )
            for code in codes
        )
