from __future__ import annotations

from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from apps.accounts.services import client_ip
from apps.audit.services import log_event
from apps.billing.models import Invoice, InvoiceItem, InvoiceStatus, Payment, Refund
from apps.clinics.models import NumberSequence
from apps.core.db import set_clinic_context

TWOPLACES = Decimal("0.01")


def money(value) -> Decimal:
    """Round each monetary amount to 2 dp half-up (per-line, then totals)."""
    return Decimal(value).quantize(TWOPLACES, rounding=ROUND_HALF_UP)


def _fy_label(d: date) -> str:
    # Indian financial year April–March
    if d.month >= 4:
        start, end = d.year, d.year + 1
    else:
        start, end = d.year - 1, d.year
    return f"{str(start)[-2:]}-{str(end)[-2:]}"


def _next_invoice_number(*, clinic, actor) -> str:
    set_clinic_context(clinic.id)
    fy = _fy_label(timezone.localdate())
    seq, _ = NumberSequence.objects.select_for_update().get_or_create(
        clinic=clinic,
        kind="invoice",
        period=fy,
        defaults={"last_value": 0, "created_by": actor},
    )
    seq.last_value += 1
    seq.save(update_fields=["last_value", "updated_at"])
    return f"{clinic.code}/{fy}/{seq.last_value:06d}"


class BillingError(Exception):
    pass


@transaction.atomic
def create_draft_invoice(*, clinic, actor, patient, request=None) -> Invoice:
    set_clinic_context(clinic.id)
    inv = Invoice.objects.create(
        clinic=clinic,
        created_by=actor,
        patient=patient,
        number=_next_invoice_number(clinic=clinic, actor=actor),
        status=InvoiceStatus.DRAFT,
    )
    return inv


def _recompute(invoice: Invoice) -> None:
    items = invoice.items.filter(voided_at__isnull=True)
    subtotal = money(sum((money(i.quantity) * money(i.unit_price) for i in items), Decimal("0")))
    tax = money(sum((money(i.tax) for i in items), Decimal("0")))
    total = money(subtotal + tax - money(invoice.discount))
    invoice.subtotal = subtotal
    invoice.tax = tax
    invoice.total = total
    invoice.save(update_fields=["subtotal", "tax", "total", "updated_at"])


@transaction.atomic
def add_charge(
    *,
    clinic,
    actor,
    invoice,
    description,
    quantity,
    unit_price,
    tax_rate=Decimal("0"),
    source_type="",
    source_id="",
    request=None,
) -> InvoiceItem:
    """Single entry point used by consultation/lab/pharmacy integrations."""
    set_clinic_context(clinic.id)
    if invoice.status != InvoiceStatus.DRAFT:
        raise BillingError("Can only add charges to draft invoices.")
    qty = money(quantity)
    price = money(unit_price)
    line_tax = money(qty * price * money(tax_rate) / Decimal("100"))
    item = InvoiceItem.objects.create(
        clinic=clinic,
        created_by=actor,
        invoice=invoice,
        description=description,
        quantity=qty,
        unit_price=price,
        tax=line_tax,
        source_type=source_type or "",
        source_id=str(source_id) if source_id else "",
    )
    _recompute(invoice)
    log_event(
        action="billing.charge",
        actor=actor,
        clinic=clinic,
        entity_type="invoice_item",
        entity_id=str(item.id),
        ip=client_ip(request) if request else None,
        metadata={"source_type": source_type, "source_id": str(source_id)},
    )
    return item


@transaction.atomic
def issue_invoice(*, clinic, actor, invoice_id, request=None) -> Invoice:
    set_clinic_context(clinic.id)
    inv = Invoice.objects.select_for_update().get(clinic=clinic, id=invoice_id)
    if inv.status != InvoiceStatus.DRAFT:
        raise BillingError("Only draft invoices can be issued.")
    _recompute(inv)
    inv.status = InvoiceStatus.ISSUED
    inv.save(update_fields=["status", "updated_at"])
    return inv


@transaction.atomic
def void_invoice(*, clinic, actor, invoice_id, request=None) -> Invoice:
    set_clinic_context(clinic.id)
    inv = Invoice.objects.select_for_update().get(clinic=clinic, id=invoice_id)
    if inv.status not in {InvoiceStatus.ISSUED, InvoiceStatus.PARTIALLY_PAID}:
        raise BillingError("Only issued/partial invoices can be voided.")
    if inv.payments.exists():
        raise BillingError("Void not allowed after payments; use refunds.")
    inv.status = InvoiceStatus.VOID
    inv.save(update_fields=["status", "updated_at"])
    return inv


def amount_due(invoice: Invoice) -> Decimal:
    paid = invoice.payments.aggregate(s=Sum("amount"))["s"] or Decimal("0")
    refunded = Refund.objects.filter(payment__invoice=invoice).aggregate(s=Sum("amount"))["s"] or Decimal("0")
    return money(invoice.total - money(paid) + money(refunded))


@transaction.atomic
def record_payment(*, clinic, actor, invoice_id, amount, method="cash", reference="", idempotency_key, request=None):
    set_clinic_context(clinic.id)
    existing = Payment.objects.filter(clinic=clinic, idempotency_key=idempotency_key).first()
    if existing:
        return existing
    inv = Invoice.objects.select_for_update().get(clinic=clinic, id=invoice_id)
    if inv.status in {InvoiceStatus.DRAFT, InvoiceStatus.VOID, InvoiceStatus.PAID}:
        raise BillingError("Invoice not payable.")
    amt = money(amount)
    due = amount_due(inv)
    if amt <= 0 or amt > due:
        raise BillingError("Payment amount invalid or exceeds amount due.")
    pay = Payment.objects.create(
        clinic=clinic,
        created_by=actor,
        invoice=inv,
        amount=amt,
        method=method,
        reference=reference,
        idempotency_key=idempotency_key,
    )
    due_after = amount_due(inv)
    inv.status = InvoiceStatus.PAID if due_after == 0 else InvoiceStatus.PARTIALLY_PAID
    inv.save(update_fields=["status", "updated_at"])
    return pay


@transaction.atomic
def record_refund(*, clinic, actor, payment_id, amount, reason, idempotency_key, request=None):
    set_clinic_context(clinic.id)
    existing = Refund.objects.filter(clinic=clinic, idempotency_key=idempotency_key).first()
    if existing:
        return existing
    pay = Payment.objects.select_for_update().get(clinic=clinic, id=payment_id)
    already = pay.refunds.aggregate(s=Sum("amount"))["s"] or Decimal("0")
    amt = money(amount)
    if amt <= 0 or money(already) + amt > money(pay.amount):
        raise BillingError("Refund exceeds amount paid.")
    ref = Refund.objects.create(
        clinic=clinic,
        created_by=actor,
        payment=pay,
        amount=amt,
        reason=reason,
        idempotency_key=idempotency_key,
    )
    inv = pay.invoice
    due = amount_due(inv)
    if due == inv.total:
        inv.status = InvoiceStatus.ISSUED
    elif due > 0:
        inv.status = InvoiceStatus.PARTIALLY_PAID
    inv.save(update_fields=["status", "updated_at"])
    return ref


def reconcile_invoice(invoice: Invoice) -> dict:
    items = invoice.items.filter(voided_at__isnull=True)
    line_sum = money(sum((money(i.quantity) * money(i.unit_price) for i in items), Decimal("0")))
    tax_sum = money(sum((money(i.tax) for i in items), Decimal("0")))
    paid = money(invoice.payments.aggregate(s=Sum("amount"))["s"] or 0)
    refunded = money(
        Refund.objects.filter(payment__invoice=invoice).aggregate(s=Sum("amount"))["s"] or 0
    )
    return {
        "subtotal_ok": line_sum == money(invoice.subtotal),
        "tax_ok": tax_sum == money(invoice.tax),
        "total_ok": money(invoice.subtotal + invoice.tax - invoice.discount) == money(invoice.total),
        "settled": money(paid - refunded),
        "due": amount_due(invoice),
    }
