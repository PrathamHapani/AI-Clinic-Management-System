from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from apps.accounts.models import User
from apps.billing.services import add_charge, create_draft_invoice, issue_invoice, record_payment
from apps.clinics.models import Clinic, ClinicMembership, Role
from apps.core.db import set_clinic_context
from apps.patients.services import create_patient
from apps.reports.selectors import revenue_report, suppress_small
from apps.staff.models import StaffProfile

pytestmark = pytest.mark.django_db


def test_suppress_small():
    assert suppress_small(3) == "<5"
    assert suppress_small(10) == 10


def test_revenue_matches_raw_payments():
    clinic = Clinic.objects.create(name="Rep C", code="REPC1", timezone="Asia/Kolkata")
    admin = User.objects.create_user(email="admin.rep@example.com", password="x", full_name="A")
    ClinicMembership.objects.create(user=admin, clinic=clinic, role=Role.CLINIC_ADMIN)
    with transaction.atomic():
        set_clinic_context(clinic.id)
        StaffProfile.objects.create(clinic=clinic, user=admin, created_by=admin)
        patient = create_patient(clinic=clinic, actor=admin, full_name="P", phone="+919911111111")
        inv = create_draft_invoice(clinic=clinic, actor=admin, patient=patient)
        add_charge(
            clinic=clinic,
            actor=admin,
            invoice=inv,
            description="Consult",
            quantity=1,
            unit_price=Decimal("100.00"),
        )
        inv = issue_invoice(clinic=clinic, actor=admin, invoice_id=inv.id)
        record_payment(
            clinic=clinic,
            actor=admin,
            invoice_id=inv.id,
            amount=Decimal("100.00"),
            idempotency_key="rep-pay-1",
        )
        today = timezone.now().astimezone(ZoneInfo("Asia/Kolkata")).date()
        report = revenue_report(clinic=clinic, day_from=today, day_to=today)
        from apps.billing.models import Payment

        raw = Payment.objects.filter(clinic=clinic).aggregate(s=Sum("amount"))["s"]
        assert Decimal(report["collected"]) == raw
