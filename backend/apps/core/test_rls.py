import uuid
from contextlib import contextmanager

import pytest
from django.db import connection, transaction

from apps.accounts.models import User
from apps.clinics.models import Clinic
from apps.core.db import set_clinic_context
from apps.core.rls_models import ClinicIsolationProbe

# Normal django_db wraps the test in atomic(); SET LOCAL (is_local=true) needs that.
# ATOMIC_REQUESTS=True gives the same guarantee for real HTTP requests.
pytestmark = pytest.mark.django_db


@contextmanager
def as_app_role():
    """
    RLS tests must not run as a superuser (BYPASSRLS).
    Local DATABASE_URL often uses postgres for migrations; switch to clinic.
    """
    with connection.cursor() as cursor:
        cursor.execute("SET ROLE clinic")
    try:
        yield
    finally:
        with connection.cursor() as cursor:
            cursor.execute("RESET ROLE")


@pytest.fixture
def user():
    return User.objects.create_user(email="rls@example.com", password="x", full_name="RLS")


@pytest.fixture
def clinic_a():
    return Clinic.objects.create(name="Clinic A", code="RLSA")


@pytest.fixture
def clinic_b():
    return Clinic.objects.create(name="Clinic B", code="RLSB")


def _create_probe(*, clinic, user, label):
    set_clinic_context(clinic.id)
    return ClinicIsolationProbe.objects.create(
        clinic=clinic, created_by=user, label=label
    )


def test_without_clinic_context_orm_sees_nothing(user, clinic_a, clinic_b):
    with as_app_role():
        _create_probe(clinic=clinic_a, user=user, label="A1")
        _create_probe(clinic=clinic_b, user=user, label="B1")
        set_clinic_context(None)
        assert ClinicIsolationProbe.objects.count() == 0


def test_clinic_a_cannot_see_clinic_b_even_with_raw_sql(user, clinic_a, clinic_b):
    with as_app_role():
        _create_probe(clinic=clinic_a, user=user, label="A1")
        _create_probe(clinic=clinic_b, user=user, label="B1")

        set_clinic_context(clinic_a.id)
        labels = list(ClinicIsolationProbe.objects.values_list("label", flat=True))
        assert labels == ["A1"]
        with connection.cursor() as cursor:
            cursor.execute("SELECT label FROM core_clinicisolationprobe ORDER BY label")
            rows = [r[0] for r in cursor.fetchall()]
        assert rows == ["A1"]


def test_composite_fk_blocks_cross_clinic_parent(user, clinic_a, clinic_b):
    with as_app_role():
        parent_b = _create_probe(clinic=clinic_b, user=user, label="parent-b")
        set_clinic_context(clinic_a.id)
        with pytest.raises(Exception):
            with transaction.atomic():
                with connection.cursor() as cursor:
                    cursor.execute(
                        """
                        INSERT INTO core_clinicisolationprobeitem
                            (id, created_at, updated_at, clinic_id, created_by_id, probe_id, note)
                        VALUES
                            (%s, NOW(), NOW(), %s, %s, %s, 'bad')
                        """,
                        [
                            str(uuid.uuid4()),
                            str(clinic_a.id),
                            str(user.id),
                            str(parent_b.id),
                        ],
                    )
