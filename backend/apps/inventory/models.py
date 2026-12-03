from django.db import models

from apps.core.models import ClinicOwnedModel, TimeStampedModel


class Item(ClinicOwnedModel):
    sku = models.CharField(max_length=40)
    name = models.CharField(max_length=150)
    generic_name = models.CharField(max_length=150, blank=True)
    drug_schedule = models.CharField(
        max_length=10,
        blank=True,
        help_text="Configurable schedule code (e.g. H, H1, X). Confirm legal rules with a pharmacist.",
    )
    requires_prescription = models.BooleanField(default=True)
    hsn = models.CharField(max_length=16, blank=True)
    gst_rate = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    reorder_level = models.DecimalField(max_digits=12, decimal_places=2, default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["clinic", "sku"], name="inventory_item_unique_sku"),
            models.UniqueConstraint(fields=["clinic", "id"], name="inventory_item_clinic_id_uniq"),
        ]


class Supplier(ClinicOwnedModel):
    name = models.CharField(max_length=150)
    phone = models.CharField(max_length=20, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["clinic", "id"], name="inventory_supplier_clinic_id_uniq"),
        ]


class PurchaseOrder(ClinicOwnedModel):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        ORDERED = "ordered", "Ordered"
        RECEIVED = "received", "Received"
        CANCELLED = "cancelled", "Cancelled"

    supplier = models.ForeignKey(Supplier, on_delete=models.PROTECT, related_name="purchase_orders")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["clinic", "id"], name="inventory_po_clinic_id_uniq"),
        ]


class PurchaseOrderItem(ClinicOwnedModel):
    purchase_order = models.ForeignKey(PurchaseOrder, on_delete=models.PROTECT, related_name="items")
    item = models.ForeignKey(Item, on_delete=models.PROTECT, related_name="po_items")
    quantity = models.DecimalField(max_digits=12, decimal_places=2)
    unit_cost = models.DecimalField(max_digits=12, decimal_places=2)
    batch_no = models.CharField(max_length=40)
    expiry = models.DateField()
    mrp = models.DecimalField(max_digits=12, decimal_places=2, default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["clinic", "id"], name="inventory_poi_clinic_id_uniq"),
        ]


class StockBatch(ClinicOwnedModel):
    item = models.ForeignKey(Item, on_delete=models.PROTECT, related_name="batches")
    batch_no = models.CharField(max_length=40)
    expiry = models.DateField()
    qty_on_hand = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    cost = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    mrp = models.DecimalField(max_digits=12, decimal_places=2, default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["clinic", "item", "batch_no"], name="inventory_batch_unique"
            ),
            models.UniqueConstraint(fields=["clinic", "id"], name="inventory_batch_clinic_id_uniq"),
            models.CheckConstraint(
                condition=models.Q(qty_on_hand__gte=0), name="inventory_qty_non_negative"
            ),
        ]


class StockMovement(TimeStampedModel):
    clinic = models.ForeignKey("clinics.Clinic", on_delete=models.PROTECT, related_name="stock_movements")
    batch = models.ForeignKey(StockBatch, on_delete=models.PROTECT, related_name="movements")
    quantity = models.DecimalField(max_digits=12, decimal_places=2)  # signed
    reason = models.CharField(max_length=40)
    reference = models.CharField(max_length=64, blank=True)

    class Meta:
        ordering = ["created_at"]
