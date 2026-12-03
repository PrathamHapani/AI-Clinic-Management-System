from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from decimal import Decimal

import pytest
from django.db import connection, transaction
from django.utils import timezone

from apps.accounts.models import User
from apps.clinics.models import Clinic, ClinicMembership, Role
from apps.core.db import set_clinic_context
from apps.inventory.models import Item, PurchaseOrder, PurchaseOrderItem, StockBatch, Supplier
from apps.inventory.services import StockError, batch_ledger_matches, receive_purchase_order
from apps.pharmacy.services import dispense_items

pytestmark = pytest.mark.django_db


def _seed_stock(clinic, user, qty="10"):
    set_clinic_context(clinic.id)
    item = Item.objects.create(
        clinic=clinic,
        created_by=user,
        sku="PCM500",
        name="Paracetamol 500",
        requires_prescription=False,
        reorder_level=2,
    )
    supplier = Supplier.objects.create(clinic=clinic, created_by=user, name="Demo Supplier")
    po = PurchaseOrder.objects.create(clinic=clinic, created_by=user, supplier=supplier)
    PurchaseOrderItem.objects.create(
        clinic=clinic,
        created_by=user,
        purchase_order=po,
        item=item,
        quantity=Decimal(qty),
        unit_cost=Decimal("2"),
        batch_no="B1",
        expiry=timezone.localdate() + timedelta(days=180),
        mrp=Decimal("5"),
    )
    receive_purchase_order(clinic=clinic, actor=user, purchase_order_id=po.id)
    batch = StockBatch.objects.get(clinic=clinic, item=item, batch_no="B1")
    return item, batch


def test_negative_stock_blocked_and_ledger():
    clinic = Clinic.objects.create(name="Inv C", code="INV1")
    user = User.objects.create_user(email="ph.inv@example.com", password="x", full_name="P")
    ClinicMembership.objects.create(user=user, clinic=clinic, role=Role.PHARMACIST)
    with transaction.atomic():
        item, batch = _seed_stock(clinic, user, "5")
        assert batch_ledger_matches(batch)
        with pytest.raises(Exception):
            with transaction.atomic():
                with connection.cursor() as c:
                    c.execute(
                        "UPDATE inventory_stockbatch SET qty_on_hand = -1 WHERE id = %s",
                        [str(batch.id)],
                    )
        with pytest.raises(StockError):
            dispense_items(
                clinic=clinic,
                actor=user,
                lines=[{"item_id": str(item.id), "quantity": "6"}],
            )


@pytest.mark.django_db(transaction=True)
def test_concurrent_last_unit_dispense():
    clinic = Clinic.objects.create(name="Inv C2", code="INV2")
    user = User.objects.create_user(email="ph.inv2@example.com", password="x", full_name="P2")
    ClinicMembership.objects.create(user=user, clinic=clinic, role=Role.PHARMACIST)
    with transaction.atomic():
        set_clinic_context(clinic.id)
        item, _ = _seed_stock(clinic, user, "1")

    def attempt():
        connection.close()
        try:
            with transaction.atomic():
                set_clinic_context(clinic.id)
                return dispense_items(
                    clinic=clinic,
                    actor=user,
                    lines=[{"item_id": str(item.id), "quantity": "1"}],
                )
        except Exception:
            return None

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: attempt(), range(2)))
    assert len([r for r in results if r is not None]) == 1
