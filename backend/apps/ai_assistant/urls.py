from django.urls import path

from apps.ai_assistant import views

urlpatterns = [
    path("ai/notes/draft/", views.NotesDraftView.as_view()),
    path("ai/outputs/<uuid:output_id>/approve/", views.OutputApproveView.as_view()),
    path("ai/outputs/<uuid:output_id>/reject/", views.OutputRejectView.as_view()),
    path("ai/transcribe/", views.TranscribeView.as_view()),
]
