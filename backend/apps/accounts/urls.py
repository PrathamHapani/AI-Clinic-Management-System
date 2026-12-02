from django.urls import path

from apps.accounts.views import (
    ChangePasswordView,
    CsrfView,
    LoginView,
    LogoutView,
    MeView,
    TwoFactorConfirmSetupView,
    TwoFactorSetupView,
    TwoFactorVerifyView,
)

urlpatterns = [
    path("me/", MeView.as_view(), name="api-me"),
    path("auth/csrf/", CsrfView.as_view(), name="api-csrf"),
    path("auth/login/", LoginView.as_view(), name="api-login"),
    path("auth/logout/", LogoutView.as_view(), name="api-logout"),
    path("auth/change-password/", ChangePasswordView.as_view(), name="api-change-password"),
    path("auth/2fa/setup/", TwoFactorSetupView.as_view(), name="api-2fa-setup"),
    path("auth/2fa/confirm/", TwoFactorConfirmSetupView.as_view(), name="api-2fa-confirm"),
    path("auth/2fa/verify/", TwoFactorVerifyView.as_view(), name="api-2fa-verify"),
]
