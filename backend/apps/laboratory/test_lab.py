from decimal import Decimal

import pytest
from django.db import transaction

from apps.accounts.models import User
from apps.clinics.models import Clinic, ClinicMembership, Role
from apps.core.db import set_clinic_context
from apps.doctors.models import DoctorProfile
from apps.laboratory.models import LabOrderStatus, LabTest, LabTestParameter
from apps.laboratory.services import compute_flag, create_lab_order, enter_results, transition_order, verify_results
from apps.patients.services import create_patient

pytestmark = pytest.mark.django_db


def test_flag_boundaries():
    assert compute_flag(value=Decimal("10"), low=Decimal("10"), high=Decimal("20")) == "normal"
    assert compute_flag(value=Decimal("9.9"), low=Decimal("10"), high=Decimal("20")) == "low"
    assert compute_flag(value=Decimal("20.1"), low=Decimal("10"), high=Decimal("20")) == "high"
    assert compute_flag(value=Decimal("1"), low=Decimal("10"), high=Decimal("20")) == "critical"


def test_lab_workflow_and_separation():
    clinic = Clinic.objects.create(name="Lab C", code="LAB1")
    doc_u = User.objects.create_user(email="doc.lab@example.com", password="x", full_name="D")
    tech_u = User.objects.create_user(email="tech.lab@example.com", password="x", full_name="T")
    tech2 = User.objects.create_user(email="tech2.lab@example.com", password="x", full_name="T2")
    ClinicMembership.objects.create(user=doc_u, clinic=clinic, role=Role.DOCTOR)
    ClinicMembership.objects.create(user=tech_u, clinic=clinic, role=Role.LAB_TECH)
    ClinicMembership.objects.create(user=tech2, clinic=clinic, role=Role.LAB_TECH)
    with transaction.atomic():
        set_clinic_context(clinic.id)
        doctor = DoctorProfile.objects.create(clinic=clinic, user=doc_u, created_by=doc_u)
        patient = create_patient(clinic=clinic, actor=doc_u, full_name="Lab P", phone="+919933333333")
        test = LabTest.objects.create(clinic=clinic, created_by=doc_u, code="CBC", name="CBC", price=200)
        param = LabTestParameter.objects.create(
            clinic=clinic, created_by=doc_u, test=test, name="Hb", unit="g/dL", ref_low=12, ref_high=16
        )
        order = create_lab_order(
            clinic=clinic,
            actor=doc_u,
            patient=patient,
            doctor=doctor,
            test_ids=[test.id],
            clinic_roles=frozenset({Role.DOCTOR}),
        )
        transition_order(
            clinic=clinic,
            actor=tech_u,
            order_id=order.id,
            to_status=LabOrderStatus.SAMPLE_COLLECTED,
            clinic_roles=frozenset({Role.LAB_TECH}),
        )
        item = order.items.get()
        enter_results(
            clinic=clinic,
            actor=tech_u,
            order_item_id=item.id,
            values={str(param.id): "11"},
            clinic_roles=frozenset({Role.LAB_TECH}),
        )
        with pytest.raises(Exception):
            verify_results(
                clinic=clinic,
                actor=tech_u,
                order_id=order.id,
                clinic_roles=frozenset({Role.LAB_TECH}),
            )
        verified = verify_results(
            clinic=clinic,
            actor=tech2,
            order_id=order.id,
            clinic_roles=frozenset({Role.LAB_TECH}),
        )
        assert verified.status == LabOrderStatus.VERIFIED
