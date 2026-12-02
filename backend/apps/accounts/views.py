from __future__ import annotations

from django.middleware.csrf import get_token
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect, ensure_csrf_cookie
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import TwoFactorDevice
from apps.accounts.serializers import (
    ChangePasswordSerializer,
    LoginSerializer,
    MeUserSerializer,
    TotpCodeSerializer,
    TwoFactorVerifySerializer,
)
from apps.accounts.services import (
    TWO_FACTOR_REQUIRED,
    change_password,
    complete_login_after_2fa,
    login_user,
    logout_user,
)
from apps.accounts.two_factor import (
    begin_setup,
    clear_pending_2fa,
    confirm_setup,
    pending_2fa_user,
    verify_recovery_code,
    verify_totp,
)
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
        result, error = login_user(
            request=request,
            login_value=serializer.validated_data["login"],
            password=serializer.validated_data["password"],
        )
        if result == "error":
            return Response({"detail": error}, status=status.HTTP_400_BAD_REQUEST)
        if result == TWO_FACTOR_REQUIRED:
            return Response({"detail": TWO_FACTOR_REQUIRED})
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


class TwoFactorSetupView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        payload = begin_setup(user=request.user)
        return Response(payload)


class TwoFactorConfirmSetupView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = TotpCodeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            recovery_codes = confirm_setup(
                user=request.user, code=serializer.validated_data["code"]
            )
        except TwoFactorDevice.DoesNotExist:
            return Response(
                {"detail": "Start setup first."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(
            {
                "detail": "ok",
                "recovery_codes": recovery_codes,
            }
        )


@method_decorator(csrf_protect, name="dispatch")
class TwoFactorVerifyView(APIView):
    """Completes login after password step when 2FA is enabled."""

    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = TwoFactorVerifySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = pending_2fa_user(request)
        if user is None:
            return Response(
                {"detail": "No pending two-factor login."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        code = serializer.validated_data["code"]
        if serializer.validated_data.get("use_recovery_code"):
            ok = verify_recovery_code(user=user, code=code)
        else:
            ok = verify_totp(user=user, code=code)
        if not ok:
            return Response(
                {"detail": "Invalid code."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        clear_pending_2fa(request)
        complete_login_after_2fa(request=request, user=user)
        return Response({"detail": "ok"})
