import uuid
from unittest.mock import MagicMock

import pytest
from django.test import RequestFactory
from rest_framework.test import force_authenticate
from rest_framework.views import APIView

from apps.accounts.models import User
from apps.clinics.models import Clinic, ClinicMembership, Role
from apps.core.middleware import ClinicContextMiddleware
from apps.core.permissions import IsClinicMember, has_role
from apps.core.views import ClinicScopedMixin

pytestmark = pytest.mark.django_db


@pytest.fixture
def user():
    return User.objects.create_user(
        email="doc@example.com", password="x", full_name="Dr Doc"
    )


@pytest.fixture
def other_user():
    return User.objects.create_user(
        email="other@example.com", password="x", full_name="Other"
    )


@pytest.fixture
def clinic():
    return Clinic.objects.create(name="Sunrise Clinic", code="SUN")


@pytest.fixture
def other_clinic():
    return Clinic.objects.create(name="Moonlight Clinic", code="MOON")


@pytest.fixture
def membership(user, clinic):
    return ClinicMembership.objects.create(
        user=user, clinic=clinic, role=Role.DOCTOR
    )


def _run_middleware(user, clinic_id=None):
    factory = RequestFactory()
    headers = {}
    if clinic_id is not None:
        headers["HTTP_X_CLINIC_ID"] = str(clinic_id)
    request = factory.get("/api/me/", **headers)
    request.user = user

    def get_response(req):
        return req

    return ClinicContextMiddleware(get_response)(request)


def test_health_endpoint(client):
    response = client.get("/api/health/")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_middleware_sets_clinic_and_roles_for_member(user, clinic, membership):
    request = _run_middleware(user, clinic.id)
    assert request.clinic == clinic
    assert request.clinic_roles == frozenset({Role.DOCTOR})


def test_middleware_collects_multiple_roles(user, clinic, membership):
    ClinicMembership.objects.create(
        user=user, clinic=clinic, role=Role.CLINIC_ADMIN
    )
    request = _run_middleware(user, clinic.id)
    assert request.clinic_roles == frozenset({Role.DOCTOR, Role.CLINIC_ADMIN})


def test_middleware_ignores_bad_uuid(user, clinic, membership):
    request = _run_middleware(user, "not-a-uuid")
    assert request.clinic is None
    assert request.clinic_roles == frozenset()


def test_middleware_ignores_unknown_clinic(user, clinic, membership):
    request = _run_middleware(user, uuid.uuid4())
    assert request.clinic is None


def test_middleware_ignores_non_member(user, clinic, other_clinic, membership):
    request = _run_middleware(user, other_clinic.id)
    assert request.clinic is None


def test_middleware_ignores_inactive_membership(user, clinic, membership):
    membership.is_active = False
    membership.save(update_fields=["is_active"])
    request = _run_middleware(user, clinic.id)
    assert request.clinic is None


def test_middleware_ignores_inactive_clinic(user, clinic, membership):
    clinic.is_active = False
    clinic.save(update_fields=["is_active"])
    request = _run_middleware(user, clinic.id)
    assert request.clinic is None


def test_is_clinic_member_allow_and_deny(user, clinic, membership):
    perm = IsClinicMember()
    view = APIView()

    allowed = _run_middleware(user, clinic.id)
    assert perm.has_permission(allowed, view) is True

    denied = _run_middleware(user, uuid.uuid4())
    assert perm.has_permission(denied, view) is False


def test_has_role_allow_and_deny(user, clinic, membership):
    doctor_only = has_role(Role.DOCTOR)()
    admin_only = has_role(Role.CLINIC_ADMIN)()
    view = APIView()
    request = _run_middleware(user, clinic.id)

    assert doctor_only.has_permission(request, view) is True
    assert admin_only.has_permission(request, view) is False


def test_clinic_scoped_mixin_filters_and_stamps(user, clinic, membership):
    class DummyView(ClinicScopedMixin, APIView):
        pass

    view = DummyView()
    view.request = _run_middleware(user, clinic.id)

    qs = MagicMock()
    qs.filter.return_value = "filtered"
    view.get_queryset = lambda: None  # unused; call mixin method via super pattern

    # Call the mixin's get_queryset with a fake super().get_queryset()
    class Base:
        def get_queryset(self):
            return qs

    class Combined(ClinicScopedMixin, Base):
        pass

    combined = Combined()
    combined.request = view.request
    assert combined.get_queryset() == "filtered"
    qs.filter.assert_called_once_with(clinic=clinic)

    serializer = MagicMock()
    combined.perform_create(serializer)
    serializer.save.assert_called_once_with(clinic=clinic, created_by=user)

    serializer.reset_mock()
    combined.perform_update(serializer)
    serializer.save.assert_called_once_with(clinic=clinic)


def test_clinic_scoped_mixin_returns_none_without_clinic(user):
    qs = MagicMock(name="qs")
    empty = MagicMock(name="empty")
    qs.none.return_value = empty

    class Base:
        def get_queryset(self):
            return qs

    class Combined(ClinicScopedMixin, Base):
        pass

    combined = Combined()
    combined.request = _run_middleware(user, None)
    assert combined.get_queryset() is empty
    qs.none.assert_called_once_with()


def test_me_requires_authentication(client):
    response = client.get("/api/me/")
    assert response.status_code in (401, 403)


def test_me_lists_clinics_and_current_context(client, user, clinic, other_clinic, membership):
    ClinicMembership.objects.create(
        user=user, clinic=clinic, role=Role.NURSE
    )
    ClinicMembership.objects.create(
        user=user, clinic=other_clinic, role=Role.RECEPTIONIST
    )
    client.force_login(user)

    response = client.get("/api/me/", HTTP_X_CLINIC_ID=str(clinic.id))
    assert response.status_code == 200
    data = response.json()
    assert data["user"]["email"] == "doc@example.com"
    assert {c["code"] for c in data["clinics"]} == {"SUN", "MOON"}
    sun = next(c for c in data["clinics"] if c["code"] == "SUN")
    assert set(sun["roles"]) == {Role.DOCTOR, Role.NURSE}
    assert data["current_clinic"]["code"] == "SUN"
    assert set(data["current_roles"]) == {Role.DOCTOR, Role.NURSE}


def test_me_without_clinic_header(client, user, clinic, membership):
    client.force_login(user)
    response = client.get("/api/me/")
    assert response.status_code == 200
    data = response.json()
    assert data["current_clinic"] is None
    assert data["current_roles"] == []
    assert len(data["clinics"]) == 1
