from django.urls import path

from apps.patient_portal import views

urlpatterns = [
    path("portal/register/", views.PortalRegisterView.as_view()),
    path("portal/verify/", views.PortalVerifyStartView.as_view()),
    path("portal/verify/confirm/", views.PortalVerifyConfirmView.as_view()),
    path("portal/me/", views.PortalMeView.as_view()),
    path("portal/patients/<uuid:patient_id>/", views.PortalPatientDetailView.as_view()),
    path("portal/patients/<uuid:patient_id>/prescriptions/", views.PortalPrescriptionsView.as_view()),
    path("portal/patients/<uuid:patient_id>/lab-reports/", views.PortalLabReportsView.as_view()),
    path("portal/patients/<uuid:patient_id>/invoices/", views.PortalInvoicesView.as_view()),
    path("portal/data-requests/", views.PortalDataRequestView.as_view()),
    path("portal/consents/withdraw/", views.PortalConsentWithdrawView.as_view()),
]
