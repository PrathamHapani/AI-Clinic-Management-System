from __future__ import annotations

from decimal import Decimal

from django.db import transaction

from apps.billing.services import add_charge
from apps.core.db import set_clinic_context
from apps.inventory.models import Item
from apps.inventory.services import StockError, allocate_fefo, apply_stock_out
from apps.pharmacy.models import Dispense, DispenseItem
from apps.prescriptions.models import PrescriptionItem


class PharmacyError(Exception):
    pass


@transaction.atomic
def dispense_items(
    *,
    clinic,
    actor,
    patient=None,
    lines: list[dict],
    invoice=None,
    request=None,
) -> Dispense:
    """
    lines: [{item_id, quantity, prescription_item_id?}]
    Confirm Schedule H/H1/X legal rules with a pharmacist before production.
    """
    set_clinic_context(clinic.id)
    disp = Dispense.objects.create(clinic=clinic, created_by=actor, patient=patient)
    for line in lines:
        item = Item.objects.get(clinic=clinic, id=line["item_id"])
        qty = Decimal(str(line["quantity"]))
        rx_item = None
        if line.get("prescription_item_id"):
            rx_item = PrescriptionItem.objects.get(
                clinic=clinic, id=line["prescription_item_id"]
            )
        elif item.requires_prescription:
            raise PharmacyError(
                f"Item {item.sku} requires a prescription (configurable schedule rule)."
            )
        allocations = allocate_fefo(clinic=clinic, item=item, quantity=qty)
        for batch, take in allocations:
            apply_stock_out(
                clinic=clinic,
                batch=batch,
                quantity=take,
                reason="dispense",
                reference=str(disp.id),
            )
            DispenseItem.objects.create(
                clinic=clinic,
                created_by=actor,
                dispense=disp,
                prescription_item=rx_item,
                batch=batch,
                quantity=take,
            )
            if invoice is not None:
                add_charge(
                    clinic=clinic,
                    actor=actor,
                    invoice=invoice,
                    description=f"Dispense {item.name} batch {batch.batch_no}",
                    quantity=take,
                    unit_price=batch.mrp,
                    tax_rate=item.gst_rate,
                    source_type="dispense_item",
                    source_id=f"{disp.id}:{batch.id}",
                    request=request,
                )
    return disp
