from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from apps.core.db import set_clinic_context
from apps.inventory.models import (
    Item,
    PurchaseOrder,
    PurchaseOrderItem,
    StockBatch,
    StockMovement,
)


class StockError(Exception):
    pass


@transaction.atomic
def receive_purchase_order(*, clinic, actor, purchase_order_id) -> PurchaseOrder:
    set_clinic_context(clinic.id)
    po = PurchaseOrder.objects.select_for_update().get(clinic=clinic, id=purchase_order_id)
    if po.status == PurchaseOrder.Status.RECEIVED:
        return po
    for line in po.items.select_related("item"):
        batch, _ = StockBatch.objects.select_for_update().get_or_create(
            clinic=clinic,
            item=line.item,
            batch_no=line.batch_no,
            defaults={
                "expiry": line.expiry,
                "qty_on_hand": Decimal("0"),
                "cost": line.unit_cost,
                "mrp": line.mrp,
                "created_by": actor,
            },
        )
        StockMovement.objects.create(
            clinic=clinic,
            batch=batch,
            quantity=line.quantity,
            reason="purchase_receive",
            reference=str(po.id),
        )
        batch.qty_on_hand = batch.qty_on_hand + line.quantity
        batch.cost = line.unit_cost
        batch.mrp = line.mrp
        batch.expiry = line.expiry
        batch.save()
    po.status = PurchaseOrder.Status.RECEIVED
    po.save(update_fields=["status", "updated_at"])
    return po


@transaction.atomic
def allocate_fefo(*, clinic, item: Item, quantity: Decimal) -> list[tuple[StockBatch, Decimal]]:
    """Return list of (batch, qty) using earliest expiry first. Locks batches."""
    set_clinic_context(clinic.id)
    need = Decimal(quantity)
    if need <= 0:
        raise StockError("Quantity must be positive.")
    today = timezone.localdate()
    batches = list(
        StockBatch.objects.select_for_update()
        .filter(clinic=clinic, item=item, qty_on_hand__gt=0, expiry__gte=today)
        .order_by("expiry", "created_at")
    )
    allocated = []
    for batch in batches:
        if need <= 0:
            break
        take = min(batch.qty_on_hand, need)
        allocated.append((batch, take))
        need -= take
    if need > 0:
        raise StockError("Insufficient non-expired stock.")
    return allocated


@transaction.atomic
def apply_stock_out(*, clinic, batch: StockBatch, quantity: Decimal, reason: str, reference: str = ""):
    set_clinic_context(clinic.id)
    batch = StockBatch.objects.select_for_update().get(pk=batch.pk)
    qty = Decimal(quantity)
    if qty <= 0:
        raise StockError("Quantity must be positive.")
    if batch.expiry < timezone.localdate():
        raise StockError("Expired batch cannot be dispensed.")
    if batch.qty_on_hand < qty:
        raise StockError("Insufficient quantity on batch.")
    batch.qty_on_hand = batch.qty_on_hand - qty
    batch.save(update_fields=["qty_on_hand", "updated_at"])
    StockMovement.objects.create(
        clinic=clinic,
        batch=batch,
        quantity=-qty,
        reason=reason,
        reference=reference,
    )
    return batch


def batch_ledger_matches(batch: StockBatch) -> bool:
    total = batch.movements.aggregate(s=Sum("quantity"))["s"] or Decimal("0")
    return total == batch.qty_on_hand


def low_stock(*, clinic):
    rows = []
    for item in Item.objects.filter(clinic=clinic):
        on_hand = (
            StockBatch.objects.filter(clinic=clinic, item=item).aggregate(s=Sum("qty_on_hand"))["s"]
            or Decimal("0")
        )
        if on_hand <= item.reorder_level:
            rows.append({"item_id": str(item.id), "sku": item.sku, "on_hand": on_hand})
    return rows


def expiring_within(*, clinic, days: int = 30):
    cutoff = timezone.localdate() + timedelta(days=days)
    return list(
        StockBatch.objects.filter(
            clinic=clinic, expiry__lte=cutoff, expiry__gte=timezone.localdate(), qty_on_hand__gt=0
        ).select_related("item")
    )
