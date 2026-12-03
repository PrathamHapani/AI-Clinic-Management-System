from __future__ import annotations

from rest_framework.permissions import SAFE_METHODS, BasePermission

from apps.core.permissions import IsClinicMember
from apps.core.services import has_permission

_READ = frozenset({"clinical.manage", "clinical.view_limited"})
_WRITE = frozenset({"clinical.manage"})
_VITALS_WRITE = frozenset({"clinical.manage", "clinical.view_limited"})


class ClinicalAccessPermission(BasePermission):
    message = "No clinical access for this clinic."

    def has_permission(self, request, view):
        if not IsClinicMember().has_permission(request, view):
            return False
        action = getattr(view, "clinical_action", None)
        codes = _READ if request.method in SAFE_METHODS else _WRITE
        if action == "vitals" and request.method not in SAFE_METHODS:
            codes = _VITALS_WRITE
        return any(
            has_permission(
                user=request.user,
                clinic=request.clinic,
                clinic_roles=getattr(request, "clinic_roles", frozenset()),
                code=c,
            )
            for c in codes
        )
