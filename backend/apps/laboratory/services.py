from __future__ import annotations

from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from apps.accounts.services import client_ip
from apps.audit.services import log_event
from apps.clinics.models import Role
from apps.core.db import set_clinic_context
from apps.laboratory.models import (
    LabOrder,
    LabOrderItem,
    LabOrderStatus,
    LabResult,
    LabTest,
    LabTestParameter,
    ResultFlag,
)

TRANSITIONS = {
    LabOrderStatus.ORDERED: {LabOrderStatus.SAMPLE_COLLECTED, LabOrderStatus.CANCELLED},
    LabOrderStatus.SAMPLE_COLLECTED: {LabOrderStatus.RESULTED, LabOrderStatus.CANCELLED},
    LabOrderStatus.RESULTED: {LabOrderStatus.VERIFIED, LabOrderStatus.CANCELLED},
    LabOrderStatus.VERIFIED: set(),
    LabOrderStatus.CANCELLED: set(),
}


class LabError(Exception):
    pass


def compute_flag(*, value: Decimal, low, high) -> str:
    if low is not None and value < low:
        # Treat far-out-of-range as critical if >20% below/above
        if low != 0 and value < low * Decimal("0.8"):
            return ResultFlag.CRITICAL
        return ResultFlag.LOW
    if high is not None and value > high:
        if high != 0 and value > high * Decimal("1.2"):
            return ResultFlag.CRITICAL
        return ResultFlag.HIGH
    return ResultFlag.NORMAL


@transaction.atomic
def create_lab_order(*, clinic, actor, patient, doctor, test_ids, encounter=None, clinic_roles=None, request=None):
    set_clinic_context(clinic.id)
    if Role.DOCTOR not in (clinic_roles or ()):
        raise LabError("Only a doctor may order lab tests.")
    order = LabOrder.objects.create(
        clinic=clinic, created_by=actor, patient=patient, doctor=doctor, encounter=encounter
    )
    for tid in test_ids:
        test = LabTest.objects.get(clinic=clinic, id=tid)
        LabOrderItem.objects.create(clinic=clinic, created_by=actor, order=order, test=test)
    log_event(
        action="lab.order",
        actor=actor,
        clinic=clinic,
        entity_type="lab_order",
        entity_id=str(order.id),
        ip=client_ip(request) if request else None,
    )
    return order


@transaction.atomic
def transition_order(*, clinic, actor, order_id, to_status, clinic_roles=None, request=None):
    set_clinic_context(clinic.id)
    order = LabOrder.objects.select_for_update().filter(clinic=clinic, id=order_id).first()
    if order is None:
        raise LabOrder.DoesNotExist
    if to_status not in TRANSITIONS.get(order.status, set()):
        raise LabError(f"Illegal transition {order.status} → {to_status}")
    if to_status == LabOrderStatus.SAMPLE_COLLECTED:
        if not (
            Role.LAB_TECH in (clinic_roles or ())
            or Role.NURSE in (clinic_roles or ())
            or Role.DOCTOR in (clinic_roles or ())
        ):
            raise LabError("Not allowed to collect sample.")
    order.status = to_status
    order.save(update_fields=["status", "updated_at"])
    order.items.update(status=to_status)
    return order


@transaction.atomic
def enter_results(*, clinic, actor, order_item_id, values: dict, clinic_roles=None, request=None):
    """values: {parameter_id: decimal_value}"""
    set_clinic_context(clinic.id)
    if Role.LAB_TECH not in (clinic_roles or ()):
        raise LabError("Only lab tech may enter results.")
    item = LabOrderItem.objects.select_for_update().filter(clinic=clinic, id=order_item_id).first()
    if item is None:
        raise LabOrderItem.DoesNotExist
    created = []
    for param_id, raw in values.items():
        param = LabTestParameter.objects.get(clinic=clinic, id=str(param_id), test=item.test)
        value = Decimal(str(raw))
        flag = compute_flag(value=value, low=param.ref_low, high=param.ref_high)
        created.append(
            LabResult.objects.create(
                clinic=clinic,
                created_by=actor,
                order_item=item,
                parameter=param,
                value=value,
                flag=flag,
                entered_by=actor,
                version=1,
            )
        )
    order = item.order
    if order.status == LabOrderStatus.SAMPLE_COLLECTED:
        order.status = LabOrderStatus.RESULTED
        order.save(update_fields=["status", "updated_at"])
        item.status = LabOrderStatus.RESULTED
        item.save(update_fields=["status", "updated_at"])
    return created


@transaction.atomic
def verify_results(*, clinic, actor, order_id, allow_same_user=False, clinic_roles=None, request=None):
    set_clinic_context(clinic.id)
    if Role.LAB_TECH not in (clinic_roles or ()) and Role.CLINIC_ADMIN not in (clinic_roles or ()):
        raise LabError("Only lab tech (or clinic admin override) may verify.")
    order = LabOrder.objects.select_for_update().filter(clinic=clinic, id=order_id).first()
    if order is None:
        raise LabOrder.DoesNotExist
    if order.status != LabOrderStatus.RESULTED:
        raise LabError("Order must be resulted before verify.")
    results = LabResult.objects.filter(clinic=clinic, order_item__order=order, verified_at__isnull=True)
    for r in results:
        if not allow_same_user and r.entered_by_id == actor.id:
            raise LabError(
                "Separation of duties: verifier must differ from enterer "
                "(clinic admin may set allow_same_user for tiny clinics)."
            )
        r.verified_by = actor
        r.verified_at = timezone.now()
        r.save(update_fields=["verified_by", "verified_at", "updated_at"])
    order.status = LabOrderStatus.VERIFIED
    order.save(update_fields=["status", "updated_at"])
    return order


def visible_results(*, clinic, order, viewer_roles, include_preliminary_for_doctor=True):
    """
    Choice: doctors may see unverified results labelled preliminary;
    patients / final clinical views wait for verified (patient portal later).
    """
    qs = LabResult.objects.filter(clinic=clinic, order_item__order=order).select_related("parameter")
    if LabOrderStatus.VERIFIED == order.status:
        return list(qs)
    if include_preliminary_for_doctor and Role.DOCTOR in (viewer_roles or ()):
        return list(qs)
    if Role.LAB_TECH in (viewer_roles or ()) or Role.CLINIC_ADMIN in (viewer_roles or ()):
        return list(qs)
    return list(qs.filter(verified_at__isnull=False))
