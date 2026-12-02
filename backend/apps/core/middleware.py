from __future__ import annotations

import uuid

from apps.core.selectors import active_memberships_for_clinic


class ClinicContextMiddleware:
    """
    Turns header X-Clinic-ID into trusted request.clinic / request.clinic_roles.
    Must run AFTER AuthenticationMiddleware so request.user is set.
    Bad or unauthorized clinic id is ignored (clinic stays None).
    """

    HEADER = "HTTP_X_CLINIC_ID"

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.clinic = None
        request.clinic_roles = frozenset()

        raw = request.META.get(self.HEADER)
        user = getattr(request, "user", None)

        if raw and user is not None and getattr(user, "is_authenticated", False):
            clinic_id = self._parse_uuid(raw)
            if clinic_id is not None:
                memberships = list(
                    active_memberships_for_clinic(user=user, clinic_id=clinic_id)
                )
                if memberships:
                    request.clinic = memberships[0].clinic
                    request.clinic_roles = frozenset(m.role for m in memberships)

        return self.get_response(request)

    @staticmethod
    def _parse_uuid(value: str):
        try:
            return uuid.UUID(str(value).strip())
        except (ValueError, TypeError, AttributeError):
            return None
