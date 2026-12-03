"""End-to-end: appointment → encounter → Rx → lab → dispense → payment."""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import User
from apps.appointments.services import book_appointment
from apps.billing.services import (
    add_charge,
    create_draft_invoice,
    issue_invoice,
    record_payment,
    reconcile_invoice,
)
from apps.clinics.models import Clinic, ClinicMembership, Role
from apps.core.db import set_clinic_context
from apps.doctors.models import DoctorProfile
from apps.inventory.models import Item, PurchaseOrder, PurchaseOrderItem, Supplier
from apps.inventory.services import receive_purchase_order
from apps.laboratory.models import LabOrderStatus, LabTest, LabTestParameter
from apps.laboratory.services import create_lab_order, enter_results, transition_order, verify_results
from apps.medical_records.services import create_encounter, sign_encounter
from apps.patients.services import create_patient
from apps.pharmacy.services import dispense_items
from apps.prescriptions.services import create_draft_prescription, issue_prescription

pytestmark = pytest.mark.django_db


def test_patient_journey_totals_and_stock():
    clinic = Clinic.objects.create(name="E2E Clinic", code="E2E1", timezone="Asia/Kolkata")
    doc_u = User.objects.create_user(email="doc.e2e@example.com", password="x", full_name="Doc")
    recv = User.objects.create_user(email="recv.e2e@example.com", password="x", full_name="Recv")
    tech = User.objects.create_user(email="tech.e2e@example.com", password="x", full_name="Tech")
    tech2 = User.objects.create_user(email="tech2.e2e@example.com", password="x", full_name="Tech2")
    pharm = User.objects.create_user(email="ph.e2e@example.com", password="x", full_name="Ph")
    for u, role in [
        (doc_u, Role.DOCTOR),
        (recv, Role.RECEPTIONIST),
        (tech, Role.LAB_TECH),
        (tech2, Role.LAB_TECH),
        (pharm, Role.PHARMACIST),
    ]:
        ClinicMembership.objects.create(user=u, clinic=clinic, role=role)

    with transaction.atomic():
        set_clinic_context(clinic.id)
        doctor = DoctorProfile.objects.create(clinic=clinic, user=doc_u, created_by=doc_u)
        patient = create_patient(
            clinic=clinic, actor=recv, full_name="E2E Patient", phone="+919955555555"
        )
        start = timezone.now() + timedelta(days=1)
        end = start + timedelta(minutes=15)
        appt = book_appointment(
            clinic=clinic,
            actor=recv,
            patient=patient,
            doctor=doctor,
            starts_at=start,
            ends_at=end,
            clinic_roles=frozenset({Role.RECEPTIONIST}),
        )
        enc = create_encounter(
            clinic=clinic,
            actor=doc_u,
            patient=patient,
            doctor=doctor,
            appointment=appt,
            clinic_roles=frozenset({Role.DOCTOR}),
            chief_complaint="cough",
        )
        rx = create_draft_prescription(
            clinic=clinic,
            actor=doc_u,
            encounter=enc,
            patient=patient,
            doctor=doctor,
            items=[{"drug_name": "Paracetamol", "dose": "500mg", "frequency": "TID"}],
            clinic_roles=frozenset({Role.DOCTOR}),
        )
        issue_prescription(
            clinic=clinic,
            actor=doc_u,
            prescription_id=rx.id,
            clinic_roles=frozenset({Role.DOCTOR}),
        )
        sign_encounter(
            clinic=clinic,
            actor=doc_u,
            encounter_id=enc.id,
            clinic_roles=frozenset({Role.DOCTOR}),
        )

        test = LabTest.objects.create(clinic=clinic, created_by=doc_u, code="GLU", name="Glucose", price=100)
        param = LabTestParameter.objects.create(
            clinic=clinic, created_by=doc_u, test=test, name="Glucose", ref_low=70, ref_high=110
        )
        order = create_lab_order(
            clinic=clinic,
            actor=doc_u,
            patient=patient,
            doctor=doctor,
            test_ids=[test.id],
            encounter=enc,
            clinic_roles=frozenset({Role.DOCTOR}),
        )
        transition_order(
            clinic=clinic,
            actor=tech,
            order_id=order.id,
            to_status=LabOrderStatus.SAMPLE_COLLECTED,
            clinic_roles=frozenset({Role.LAB_TECH}),
        )
        item = order.items.get()
        enter_results(
            clinic=clinic,
            actor=tech,
            order_item_id=item.id,
            values={str(param.id): "95"},
            clinic_roles=frozenset({Role.LAB_TECH}),
        )
        verify_results(
            clinic=clinic,
            actor=tech2,
            order_id=order.id,
            clinic_roles=frozenset({Role.LAB_TECH}),
        )

        med = Item.objects.create(
            clinic=clinic,
            created_by=pharm,
            sku="PCM",
            name="Paracetamol",
            requires_prescription=False,
            gst_rate=Decimal("12"),
        )
        supplier = Supplier.objects.create(clinic=clinic, created_by=pharm, name="Supp")
        po = PurchaseOrder.objects.create(clinic=clinic, created_by=pharm, supplier=supplier)
        PurchaseOrderItem.objects.create(
            clinic=clinic,
            created_by=pharm,
            purchase_order=po,
            item=med,
            quantity=Decimal("20"),
            unit_cost=Decimal("2"),
            batch_no="E2EB1",
            expiry=timezone.localdate() + timedelta(days=365),
            mrp=Decimal("10"),
        )
        receive_purchase_order(clinic=clinic, actor=pharm, purchase_order_id=po.id)

        inv = create_draft_invoice(clinic=clinic, actor=recv, patient=patient)
        add_charge(
            clinic=clinic,
            actor=recv,
            invoice=inv,
            description="Consultation",
            quantity=1,
            unit_price=Decimal("300"),
            tax_rate=Decimal("0"),
            source_type="consultation",
            source_id=str(appt.id),
        )
        dispense_items(
            clinic=clinic,
            actor=pharm,
            patient=patient,
            lines=[{"item_id": str(med.id), "quantity": "2"}],
            invoice=inv,
        )
        inv = issue_invoice(clinic=clinic, actor=recv, invoice_id=inv.id)
        record_payment(
            clinic=clinic,
            actor=recv,
            invoice_id=inv.id,
            amount=inv.total,
            idempotency_key="e2e-pay-1",
        )
        report = reconcile_invoice(inv)
        assert report["total_ok"]
        assert report["due"] == Decimal("0.00")
        med_batch_qty = med.batches.get().qty_on_hand
        assert med_batch_qty == Decimal("18")
