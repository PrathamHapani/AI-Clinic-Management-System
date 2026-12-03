from django.urls import path

from apps.prescriptions import views

urlpatterns = [
    path("prescriptions/", views.PrescriptionListCreateView.as_view()),
    path("prescriptions/<uuid:prescription_id>/issue/", views.PrescriptionIssueView.as_view()),
    path("prescriptions/<uuid:prescription_id>/revise/", views.PrescriptionReviseView.as_view()),
    path("prescriptions/<uuid:prescription_id>/cancel/", views.PrescriptionCancelView.as_view()),
    path("prescriptions/<uuid:prescription_id>/pdf/", views.PrescriptionPdfView.as_view()),
]
