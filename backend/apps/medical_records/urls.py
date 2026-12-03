from django.urls import path

from apps.medical_records import views

urlpatterns = [
    path("encounters/", views.EncounterListCreateView.as_view()),
    path("encounters/<uuid:encounter_id>/", views.EncounterDetailView.as_view()),
    path("encounters/<uuid:encounter_id>/sign/", views.EncounterSignView.as_view()),
    path("encounters/<uuid:encounter_id>/addenda/", views.EncounterAddendumView.as_view()),
    path("encounters/<uuid:encounter_id>/vitals/", views.EncounterVitalsView.as_view()),
    path("encounters/<uuid:encounter_id>/diagnoses/", views.EncounterDiagnosisView.as_view()),
    path("patients/<uuid:patient_id>/history/", views.PatientHistoryView.as_view()),
    path("documents/", views.DocumentUploadView.as_view()),
    path("documents/<uuid:document_id>/download/", views.DocumentDownloadView.as_view()),
]
