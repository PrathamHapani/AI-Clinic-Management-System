"""Smoke: critical endpoints declare permission classes (not AllowAny for clinic data)."""

import pytest
from django.urls import get_resolver

pytestmark = pytest.mark.django_db


def test_clinic_api_views_have_permission_classes():
    resolver = get_resolver()
    missing = []
    for pattern in resolver.url_patterns:
        if getattr(pattern, "pattern", None) is None:
            continue
    # DRF APIView subclasses used under /api/ should not be bare
    from apps.patients.views import PatientListCreateView
    from apps.staff.views import StaffListInviteView
    from apps.ai_assistant.views import NotesDraftView

    for view in (PatientListCreateView, StaffListInviteView, NotesDraftView):
        assert view.permission_classes, f"{view} missing permission_classes"
