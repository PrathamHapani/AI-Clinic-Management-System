from django.urls import path

from apps.reports import views

urlpatterns = [
    path("reports/appointments/", views.AppointmentsReportView.as_view()),
    path("reports/revenue/", views.RevenueReportView.as_view()),
    path("reports/patients/", views.PatientsReportView.as_view()),
    path("reports/inventory/", views.InventoryReportView.as_view()),
    path("reports/laboratory/", views.LaboratoryReportView.as_view()),
    path("dashboard/", views.DashboardView.as_view()),
]
