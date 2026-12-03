from decimal import Decimal

import pytest
from django.db import transaction

from apps.accounts.models import User
from apps.billing.services import (
    add_charge,
    create_draft_invoice,
    issue_invoice,
    record_payment,
    record_refund,
    reconcile_invoice,
)
from apps.clinics.models import Clinic, ClinicMembership, Role
from apps.core.db import set_clinic_context
from apps.patients.services import create_patient

pytestmark = pytest.mark.django_db


def test_billing_idempotency_and_reconciliation():
    clinic = Clinic.objects.create(name="Bill C", code="BIL1")
    user = User.objects.create_user(email="acc.bill@example.com", password="x", full_name="A")
    ClinicMembership.objects.create(user=user, clinic=clinic, role=Role.ACCOUNTANT)
    with transaction.atomic():
        set_clinic_context(clinic.id)
        patient = create_patient(clinic=clinic, actor=user, full_name="Bill P", phone="+919944444444")
        inv = create_draft_invoice(clinic=clinic, actor=user, patient=patient)
        add_charge(
            clinic=clinic,
            actor=user,
            invoice=inv,
            description="Consult",
            quantity=1,
            unit_price=Decimal("100.00"),
            tax_rate=Decimal("18"),
            source_type="consult",
            source_id="1",
        )
        inv = issue_invoice(clinic=clinic, actor=user, invoice_id=inv.id)
        p1 = record_payment(
            clinic=clinic,
            actor=user,
            invoice_id=inv.id,
            amount=Decimal("50"),
            idempotency_key="pay-1",
        )
        p2 = record_payment(
            clinic=clinic,
            actor=user,
            invoice_id=inv.id,
            amount=Decimal("50"),
            idempotency_key="pay-1",
        )
        assert p1.id == p2.id
        record_payment(
            clinic=clinic,
            actor=user,
            invoice_id=inv.id,
            amount=Decimal("68"),
            idempotency_key="pay-2",
        )
        inv.refresh_from_db()
        report = reconcile_invoice(inv)
        assert report["subtotal_ok"] and report["tax_ok"] and report["total_ok"]
        assert report["due"] == Decimal("0.00")
