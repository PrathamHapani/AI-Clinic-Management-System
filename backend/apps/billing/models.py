from django.db import models

from apps.core.models import ClinicOwnedModel


class BillableService(ClinicOwnedModel):
    code = models.CharField(max_length=32)
    name = models.CharField(max_length=150)
    price = models.DecimalField(max_digits=12, decimal_places=2)
    tax_rate = models.DecimalField(max_digits=5, decimal_places=2, default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["clinic", "code"], name="billing_service_unique_code"),
            models.UniqueConstraint(fields=["clinic", "id"], name="billing_service_clinic_id_uniq"),
        ]


class InvoiceStatus(models.TextChoices):
    DRAFT = "draft", "Draft"
    ISSUED = "issued", "Issued"
    PARTIALLY_PAID = "partially_paid", "Partially paid"
    PAID = "paid", "Paid"
    VOID = "void", "Void"


class Invoice(ClinicOwnedModel):
    patient = models.ForeignKey("patients.Patient", on_delete=models.PROTECT, related_name="invoices")
    number = models.CharField(max_length=40)
    status = models.CharField(max_length=20, choices=InvoiceStatus.choices, default=InvoiceStatus.DRAFT)
    subtotal = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    tax = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    discount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    total = models.DecimalField(max_digits=12, decimal_places=2, default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["clinic", "number"], name="billing_invoice_unique_number"),
            models.UniqueConstraint(fields=["clinic", "id"], name="billing_invoice_clinic_id_uniq"),
        ]


class InvoiceItem(ClinicOwnedModel):
    invoice = models.ForeignKey(Invoice, on_delete=models.PROTECT, related_name="items")
    description = models.CharField(max_length=255)
    quantity = models.DecimalField(max_digits=12, decimal_places=2, default=1)
    unit_price = models.DecimalField(max_digits=12, decimal_places=2)
    tax = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    source_type = models.CharField(max_length=64, blank=True)
    source_id = models.CharField(max_length=128, blank=True)
    voided_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["clinic", "id"], name="billing_invoiceitem_clinic_id_uniq"),
            models.UniqueConstraint(
                fields=["clinic", "source_type", "source_id"],
                condition=models.Q(voided_at__isnull=True) & ~models.Q(source_id=""),
                name="billing_one_active_charge_per_source",
            ),
        ]


class Payment(ClinicOwnedModel):
    invoice = models.ForeignKey(Invoice, on_delete=models.PROTECT, related_name="payments")
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    method = models.CharField(max_length=40, default="cash")
    reference = models.CharField(max_length=100, blank=True)
    idempotency_key = models.CharField(max_length=64)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["clinic", "idempotency_key"], name="billing_payment_idempotency"
            ),
            models.UniqueConstraint(fields=["clinic", "id"], name="billing_payment_clinic_id_uniq"),
        ]


class Refund(ClinicOwnedModel):
    payment = models.ForeignKey(Payment, on_delete=models.PROTECT, related_name="refunds")
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    reason = models.CharField(max_length=255)
    idempotency_key = models.CharField(max_length=64)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["clinic", "idempotency_key"], name="billing_refund_idempotency"
            ),
            models.UniqueConstraint(fields=["clinic", "id"], name="billing_refund_clinic_id_uniq"),
        ]
