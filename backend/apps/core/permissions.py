from __future__ import annotations

from rest_framework.permissions import BasePermission


class IsClinicMember(BasePermission):
    """
    User must be authenticated AND middleware must have resolved a clinic.
    Platform admins still need an explicit clinic header + membership
    unless a later phase adds a separate admin path.
    """

    message = "Clinic membership required."

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and getattr(request, "clinic", None) is not None
        )


def has_role(*roles: str):
    """
    Factory: allow only if the user has at least one of the given roles
    in the current clinic (from request.clinic_roles frozenset).
    """

    allowed = frozenset(roles)

    class HasRole(BasePermission):
        message = "You do not have the required role for this clinic."

        def has_permission(self, request, view):
            if not IsClinicMember().has_permission(request, view):
                return False
            return bool(allowed.intersection(getattr(request, "clinic_roles", frozenset())))

    return HasRole
