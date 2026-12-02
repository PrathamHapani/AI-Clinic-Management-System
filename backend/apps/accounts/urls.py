from django.urls import path

from apps.accounts.views import (
    ChangePasswordView,
    CsrfView,
    LoginView,
    LogoutView,
    MeView,
)

urlpatterns = [
    path("me/", MeView.as_view(), name="api-me"),
    path("auth/csrf/", CsrfView.as_view(), name="api-csrf"),
    path("auth/login/", LoginView.as_view(), name="api-login"),
    path("auth/logout/", LogoutView.as_view(), name="api-logout"),
    path("auth/change-password/", ChangePasswordView.as_view(), name="api-change-password"),
]
