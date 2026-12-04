"""Discover concrete clinic-owned tables from Django models."""

from __future__ import annotations

from django.apps import apps

from apps.core.models import ClinicOwnedModel


def clinic_owned_tables() -> list[str]:
    tables: list[str] = []
    for model in apps.get_models():
        if model._meta.abstract:
            continue
        if issubclass(model, ClinicOwnedModel) and model is not ClinicOwnedModel:
            tables.append(model._meta.db_table)
    return sorted(set(tables))


# Extra clinic-scoped tables that are not ClinicOwnedModel subclasses but must have RLS.
EXTRA_CLINIC_TABLES = (
    "appointments_appointmentstatushistory",
    "inventory_stockmovement",
    "notifications_deliveryattempt",
    "patient_portal_portalaccess",
    "patient_portal_portalverificationchallenge",
    "audit_auditevent",
)


def all_clinic_scoped_tables() -> list[str]:
    return sorted(set(clinic_owned_tables()) | set(EXTRA_CLINIC_TABLES))


APPEND_ONLY_TABLES = (
    "audit_auditevent",
    "inventory_stockmovement",
    "appointments_appointmentstatushistory",
    "notifications_deliveryattempt",
)
