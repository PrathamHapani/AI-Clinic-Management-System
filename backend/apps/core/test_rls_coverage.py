"""Prove RLS on every clinic-scoped table when running as the app role."""

from __future__ import annotations

import uuid
from contextlib import contextmanager

import pytest
from django.db import connection, transaction

from apps.accounts.models import User
from apps.clinics.models import Clinic
from apps.core.clinic_tables import (
    APPEND_ONLY_TABLES,
    all_clinic_scoped_tables,
    clinic_owned_tables,
)
from apps.core.db import set_clinic_context
from apps.core.rls_models import ClinicIsolationProbe

pytestmark = pytest.mark.django_db


@contextmanager
def as_app_role():
    with connection.cursor() as cursor:
        cursor.execute("SET ROLE clinic")
    try:
        yield
    finally:
        with connection.cursor() as cursor:
            cursor.execute("RESET ROLE")


def test_every_clinic_owned_table_has_force_rls_and_policy():
    tables = clinic_owned_tables()
    assert tables, "expected ClinicOwnedModel tables"
    with connection.cursor() as cursor:
        for table in tables:
            cursor.execute(
                """
                SELECT c.relrowsecurity, c.relforcerowsecurity
                FROM pg_class c
                JOIN pg_namespace n ON n.oid = c.relnamespace
                WHERE n.nspname = 'public' AND c.relname = %s
                """,
                [table],
            )
            row = cursor.fetchone()
            assert row is not None, f"missing table {table}"
            assert row[0] is True, f"{table} RLS not enabled"
            assert row[1] is True, f"{table} FORCE RLS not set"
            cursor.execute(
                "SELECT count(*) FROM pg_policies WHERE schemaname='public' AND tablename=%s",
                [table],
            )
            assert cursor.fetchone()[0] >= 1, f"{table} has no policy"


def test_extra_clinic_tables_have_rls():
    with connection.cursor() as cursor:
        for table in all_clinic_scoped_tables():
            cursor.execute(
                """
                SELECT c.relrowsecurity, c.relforcerowsecurity
                FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
                WHERE n.nspname='public' AND c.relname=%s
                """,
                [table],
            )
            row = cursor.fetchone()
            assert row and row[0] and row[1], f"{table} missing ENABLE/FORCE RLS"


def test_app_role_without_context_sees_zero_rows_on_clinic_tables():
    user = User.objects.create_user(email="rls.cov@example.com", password="x", full_name="R")
    clinic_a = Clinic.objects.create(name="Cov A", code="COVA1")
    clinic_b = Clinic.objects.create(name="Cov B", code="COVB1")
    with as_app_role():
        set_clinic_context(clinic_a.id)
        ClinicIsolationProbe.objects.create(clinic=clinic_a, created_by=user, label="a")
        set_clinic_context(clinic_b.id)
        ClinicIsolationProbe.objects.create(clinic=clinic_b, created_by=user, label="b")
        set_clinic_context(None)
        with connection.cursor() as cursor:
            for table in all_clinic_scoped_tables():
                cursor.execute(
                    """
                    SELECT 1 FROM information_schema.columns
                    WHERE table_schema='public' AND table_name=%s AND column_name='clinic_id'
                    """,
                    [table],
                )
                if not cursor.fetchone():
                    continue
                cursor.execute(f'SELECT count(*) FROM "{table}"')  # noqa: S608 — table from model registry
                assert cursor.fetchone()[0] == 0, f"{table} leaked rows without clinic context"


def test_app_role_cannot_read_or_write_other_clinic_with_raw_sql():
    user = User.objects.create_user(email="rls.x@example.com", password="x", full_name="R")
    clinic_a = Clinic.objects.create(name="X A", code="RLSXA")
    clinic_b = Clinic.objects.create(name="X B", code="RLSXB")
    with as_app_role():
        set_clinic_context(clinic_b.id)
        probe_b = ClinicIsolationProbe.objects.create(
            clinic=clinic_b, created_by=user, label="secret-b"
        )
        set_clinic_context(clinic_a.id)
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT label FROM core_clinicisolationprobe WHERE id = %s",
                [str(probe_b.id)],
            )
            assert cursor.fetchone() is None
            cursor.execute(
                "UPDATE core_clinicisolationprobe SET label = 'hacked' WHERE id = %s",
                [str(probe_b.id)],
            )
            assert cursor.rowcount == 0
            with pytest.raises(Exception):
                with transaction.atomic():
                    cursor.execute(
                        """
                        INSERT INTO core_clinicisolationprobe
                          (id, created_at, updated_at, clinic_id, created_by_id, label)
                        VALUES (%s, NOW(), NOW(), %s, %s, 'evil')
                        """,
                        [str(uuid.uuid4()), str(clinic_b.id), str(user.id)],
                    )


def test_append_only_tables_reject_update_delete_as_app_role():
    """Privilege or trigger must block UPDATE/DELETE for append-only ledgers."""
    with as_app_role():
        with connection.cursor() as cursor:
            for table in APPEND_ONLY_TABLES:
                # Privilege check: UPDATE should be revoked for clinic on these tables
                cursor.execute(
                    """
                    SELECT has_table_privilege('clinic', %s, 'UPDATE'),
                           has_table_privilege('clinic', %s, 'DELETE')
                    """,
                    [table, table],
                )
                can_update, can_delete = cursor.fetchone()
                assert can_update is False, f"{table} still allows UPDATE for clinic"
                assert can_delete is False, f"{table} still allows DELETE for clinic"
