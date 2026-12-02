from __future__ import annotations

from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.serializers import MeUserSerializer
from apps.core.selectors import clinics_with_roles_for_user


class MeView(APIView):
    """
    Current session user + clinic memberships.
    current_clinic / current_roles come from ClinicContextMiddleware (X-Clinic-ID).
    """

    permission_classes = [IsAuthenticated]

    def get(self, request):
        clinics = clinics_with_roles_for_user(user=request.user)
        clinic = getattr(request, "clinic", None)
        roles = getattr(request, "clinic_roles", frozenset())
        return Response(
            {
                "user": MeUserSerializer(request.user).data,
                "clinics": clinics,
                "current_clinic": (
                    {
                        "id": str(clinic.id),
                        "name": clinic.name,
                        "code": clinic.code,
                        "timezone": clinic.timezone,
                        "ai_enabled": clinic.ai_enabled,
                    }
                    if clinic is not None
                    else None
                ),
                "current_roles": sorted(roles),
            }
        )
