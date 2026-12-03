from django.urls import path

from apps.billing import views

urlpatterns = [
    path("billing/services/", views.ServiceCatalogView.as_view()),
    path("invoices/", views.InvoiceListCreateView.as_view()),
    path("invoices/<uuid:invoice_id>/issue/", views.InvoiceIssueView.as_view()),
    path("invoices/<uuid:invoice_id>/void/", views.InvoiceVoidView.as_view()),
    path("invoices/<uuid:invoice_id>/charges/", views.InvoiceChargeView.as_view()),
    path("payments/", views.PaymentCreateView.as_view()),
    path("refunds/", views.RefundCreateView.as_view()),
    path("billing/summary/", views.BillingSummaryView.as_view()),
]
