from __future__ import annotations

from datetime import datetime, time, timezone as dt_timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

from django.db.models import Count, F, Sum
from django.db.models.functions import TruncDate
from django.utils import timezone

from apps.appointments.models import Appointment, AppointmentStatus
from apps.billing.models import Invoice, InvoiceStatus, Payment, Refund
from apps.inventory.models import Item, StockBatch
from apps.laboratory.models import LabOrder, LabResult, ResultFlag
from apps.patients.models import Patient


def _clinic_tz(clinic):
    return ZoneInfo(clinic.timezone or "Asia/Kolkata")


def clinic_day_bounds(*, clinic, day_from, day_to):
    """Inclusive calendar dates in clinic TZ → aware UTC datetimes [start, end)."""
    tz = _clinic_tz(clinic)
    start = datetime.combine(day_from, time.min, tzinfo=tz)
    end = datetime.combine(day_to, time.max, tzinfo=tz)
    return start.astimezone(dt_timezone.utc), end.astimezone(dt_timezone.utc)


def suppress_small(n: int, threshold: int = 5) -> str | int:
    if n < threshold:
        return f"<{threshold}"
    return n


def appointment_report(*, clinic, day_from, day_to, doctor_id=None):
    start, end = clinic_day_bounds(clinic=clinic, day_from=day_from, day_to=day_to)
    qs = Appointment.objects.filter(clinic=clinic, starts_at__gte=start, starts_at__lte=end)
    if doctor_id:
        qs = qs.filter(doctor_id=doctor_id)
    by_status = dict(
        qs.values("status").annotate(c=Count("id")).values_list("status", "c")
    )
    by_doctor = list(
        qs.values("doctor_id").annotate(c=Count("id")).order_by("-c")
    )
    by_day = list(
        qs.annotate(day=TruncDate("starts_at", tzinfo=_clinic_tz(clinic)))
        .values("day")
        .annotate(c=Count("id"))
        .order_by("day")
    )
    total = qs.count()
    no_shows = by_status.get(AppointmentStatus.NO_SHOW, 0)
    return {
        "total": total,
        "by_status": by_status,
        "by_doctor": [{"doctor_id": str(r["doctor_id"]), "count": r["c"]} for r in by_doctor],
        "by_day": [{"day": r["day"].isoformat(), "count": r["c"]} for r in by_day if r["day"]],
        "no_show_rate": float(no_shows / total) if total else 0.0,
    }


def revenue_report(*, clinic, day_from, day_to):
    start, end = clinic_day_bounds(clinic=clinic, day_from=day_from, day_to=day_to)
    invoices = Invoice.objects.filter(
        clinic=clinic,
        created_at__gte=start,
        created_at__lte=end,
    ).exclude(status=InvoiceStatus.VOID)
    invoiced = invoices.aggregate(s=Sum("total"))["s"] or Decimal("0")
    payments = Payment.objects.filter(
        clinic=clinic, created_at__gte=start, created_at__lte=end
    )
    collected = payments.aggregate(s=Sum("amount"))["s"] or Decimal("0")
    refunded = (
        Refund.objects.filter(clinic=clinic, created_at__gte=start, created_at__lte=end).aggregate(
            s=Sum("amount")
        )["s"]
        or Decimal("0")
    )
    by_method = list(
        payments.values("method").annotate(s=Sum("amount")).order_by("-s")
    )
    outstanding = invoices.exclude(
        status__in=[InvoiceStatus.PAID, InvoiceStatus.VOID, InvoiceStatus.DRAFT]
    ).aggregate(s=Sum("total"))["s"] or Decimal("0")
    return {
        "invoiced": str(invoiced),
        "collected": str(collected),
        "refunded": str(refunded),
        "net_collected": str(collected - refunded),
        "outstanding": str(outstanding),
        "by_method": [{"method": r["method"], "amount": str(r["s"])} for r in by_method],
    }


def patient_report(*, clinic, day_from, day_to):
    start, end = clinic_day_bounds(clinic=clinic, day_from=day_from, day_to=day_to)
    new_qs = Patient.objects.filter(clinic=clinic, created_at__gte=start, created_at__lte=end)
    by_sex = list(new_qs.values("sex").annotate(c=Count("id")))
    return {
        "new_patients": new_qs.count(),
        "by_sex": [
            {"sex": r["sex"], "count": suppress_small(r["c"])} for r in by_sex
        ],
    }


def inventory_report(*, clinic):
    low = list(
        Item.objects.filter(clinic=clinic)
        .annotate(on_hand=Sum("batches__qty_on_hand"))
        .filter(on_hand__lte=F("reorder_level"))
        .values("id", "sku", "name", "on_hand", "reorder_level")
    )
    from datetime import timedelta

    expiry_cut = timezone.localdate() + timedelta(days=90)
    expiring = list(
        StockBatch.objects.filter(clinic=clinic, expiry__lte=expiry_cut, qty_on_hand__gt=0)
        .values("item_id", "batch_no", "expiry", "qty_on_hand")[:50]
    )
    from django.db.models import DecimalField, ExpressionWrapper

    value = (
        StockBatch.objects.filter(clinic=clinic).aggregate(
            s=Sum(
                ExpressionWrapper(
                    F("qty_on_hand") * F("cost"),
                    output_field=DecimalField(max_digits=18, decimal_places=2),
                )
            )
        )["s"]
        or Decimal("0")
    )
    return {
        "low_stock": [
            {
                "item_id": str(r["id"]),
                "sku": r["sku"],
                "name": r["name"],
                "on_hand": str(r["on_hand"] or 0),
            }
            for r in low
        ],
        "expiring": [
            {
                "item_id": str(r["item_id"]),
                "batch_no": r["batch_no"],
                "expiry": r["expiry"].isoformat(),
                "qty": str(r["qty_on_hand"]),
            }
            for r in expiring
        ],
        "stock_value": str(value),
    }


def laboratory_report(*, clinic, day_from, day_to):
    start, end = clinic_day_bounds(clinic=clinic, day_from=day_from, day_to=day_to)
    orders = LabOrder.objects.filter(clinic=clinic, created_at__gte=start, created_at__lte=end)
    abnormal = LabResult.objects.filter(
        clinic=clinic,
        created_at__gte=start,
        created_at__lte=end,
        flag__in=[ResultFlag.HIGH, ResultFlag.LOW, ResultFlag.CRITICAL],
    ).count()
    return {
        "orders": orders.count(),
        "abnormal_results": abnormal,
    }


def dashboard_for_roles(*, clinic, actor, clinic_roles, day_from, day_to):
    from apps.core.services import has_permission
    from apps.clinics.models import Role

    cards = {}
    if has_permission(
        user=actor, clinic=clinic, clinic_roles=clinic_roles, code="reports.manage"
    ) or has_permission(
        user=actor, clinic=clinic, clinic_roles=clinic_roles, code="reports.view"
    ):
        cards["appointments"] = appointment_report(
            clinic=clinic, day_from=day_from, day_to=day_to
        )
        cards["revenue"] = revenue_report(clinic=clinic, day_from=day_from, day_to=day_to)
        cards["patients"] = patient_report(clinic=clinic, day_from=day_from, day_to=day_to)
    elif has_permission(
        user=actor, clinic=clinic, clinic_roles=clinic_roles, code="reports.view_own"
    ):
        from apps.doctors.models import DoctorProfile

        doc = DoctorProfile.objects.filter(clinic=clinic, user=actor).first()
        cards["appointments"] = appointment_report(
            clinic=clinic,
            day_from=day_from,
            day_to=day_to,
            doctor_id=doc.id if doc else None,
        )
    elif has_permission(
        user=actor, clinic=clinic, clinic_roles=clinic_roles, code="reports.view_limited"
    ):
        if Role.PHARMACIST in clinic_roles:
            cards["inventory"] = inventory_report(clinic=clinic)
        if Role.LAB_TECH in clinic_roles:
            cards["laboratory"] = laboratory_report(
                clinic=clinic, day_from=day_from, day_to=day_to
            )
        if Role.RECEPTIONIST in clinic_roles:
            cards["appointments"] = appointment_report(
                clinic=clinic, day_from=day_from, day_to=day_to
            )
    return cards
