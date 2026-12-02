from __future__ import annotations

from django.middleware.csrf import get_token
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect, ensure_csrf_cookie
from rest_framework import status
from rest_framework.authentication import SessionAuthentication
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.serializers import (
    ChangePasswordSerializer,
    LoginSerializer,
    MeUserSerializer,
)
from apps.accounts.services import change_password, login_user, logout_user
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


@method_decorator(ensure_csrf_cookie, name="dispatch")
class CsrfView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request):
        return Response({"csrfToken": get_token(request)})


@method_decorator(csrf_protect, name="dispatch")
class LoginView(APIView):
    """Session login. Requires CSRF. Never reveals whether the account exists."""

    # Empty auth classes: SessionAuthentication skips CSRF for anonymous users.
    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        ok, error = login_user(
            request=request,
            login_value=serializer.validated_data["login"],
            password=serializer.validated_data["password"],
        )
        if not ok:
            return Response({"detail": error}, status=status.HTTP_400_BAD_REQUEST)
        return Response({"detail": "ok"})


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        logout_user(request=request)
        return Response({"detail": "ok"})


class ChangePasswordView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        ok, error = change_password(
            request=request,
            current_password=serializer.validated_data["current_password"],
            new_password=serializer.validated_data["new_password"],
        )
        if not ok:
            return Response({"detail": error}, status=status.HTTP_400_BAD_REQUEST)
        return Response({"detail": "ok"})
