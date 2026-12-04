from rest_framework.response import Response
from rest_framework.views import APIView

from apps.billing.models import BillableService, Invoice
from apps.billing.services import (
    BillingError,
    add_charge,
    create_draft_invoice,
    issue_invoice,
    record_payment,
    record_refund,
    reconcile_invoice,
    void_invoice,
)
from apps.core.db import set_clinic_context
from apps.core.permissions import IsClinicMember
from apps.core.services import has_permission
from apps.patients.models import Patient


class BillingAccess(IsClinicMember):
    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False
        return any(
            has_permission(
                user=request.user,
                clinic=request.clinic,
                clinic_roles=request.clinic_roles,
                code=c,
            )
            for c in ("billing.manage", "billing.view_limited", "billing.view_own", "billing.refund_payment")
        )


class ServiceCatalogView(APIView):
    permission_classes = [BillingAccess]

    def get(self, request):
        set_clinic_context(request.clinic.id)
        qs = BillableService.objects.filter(clinic=request.clinic)
        return Response([{"id": str(s.id), "code": s.code, "name": s.name, "price": str(s.price)} for s in qs])

    def post(self, request):
        set_clinic_context(request.clinic.id)
        s = BillableService.objects.create(
            clinic=request.clinic,
            created_by=request.user,
            code=request.data["code"],
            name=request.data["name"],
            price=request.data["price"],
            tax_rate=request.data.get("tax_rate", 0),
        )
        return Response({"id": str(s.id)}, status=201)


class InvoiceListCreateView(APIView):
    permission_classes = [BillingAccess]

    def get(self, request):
        from apps.core.list_helpers import paginated_response

        set_clinic_context(request.clinic.id)
        qs = (
            Invoice.objects.filter(clinic=request.clinic)
            .select_related("patient")
            .order_by("-created_at")
        )
        return paginated_response(
            request=request,
            view=self,
            queryset=qs,
            serialize_many=lambda page: [
                {"id": str(i.id), "number": i.number, "status": i.status, "total": str(i.total)}
                for i in page
            ],
        )

    def post(self, request):
        set_clinic_context(request.clinic.id)
        patient = Patient.objects.filter(clinic=request.clinic, id=request.data.get("patient_id")).first()
        if not patient:
            return Response({"detail": "patient not found"}, status=404)
        inv = create_draft_invoice(clinic=request.clinic, actor=request.user, patient=patient, request=request)
        return Response({"id": str(inv.id), "number": inv.number}, status=201)


class InvoiceIssueView(APIView):
    permission_classes = [BillingAccess]

    def post(self, request, invoice_id):
        try:
            inv = issue_invoice(clinic=request.clinic, actor=request.user, invoice_id=invoice_id, request=request)
        except Exception as exc:
            return Response({"detail": str(exc)}, status=400)
        return Response({"id": str(inv.id), "status": inv.status, "total": str(inv.total)})


class InvoiceVoidView(APIView):
    permission_classes = [BillingAccess]

    def post(self, request, invoice_id):
        try:
            inv = void_invoice(clinic=request.clinic, actor=request.user, invoice_id=invoice_id, request=request)
        except Exception as exc:
            return Response({"detail": str(exc)}, status=400)
        return Response({"id": str(inv.id), "status": inv.status})


class InvoiceChargeView(APIView):
    permission_classes = [BillingAccess]

    def post(self, request, invoice_id):
        set_clinic_context(request.clinic.id)
        inv = Invoice.objects.filter(clinic=request.clinic, id=invoice_id).first()
        if not inv:
            return Response({"detail": "Not found"}, status=404)
        try:
            item = add_charge(
                clinic=request.clinic,
                actor=request.user,
                invoice=inv,
                description=request.data["description"],
                quantity=request.data.get("quantity", 1),
                unit_price=request.data["unit_price"],
                tax_rate=request.data.get("tax_rate", 0),
                source_type=request.data.get("source_type", ""),
                source_id=request.data.get("source_id", ""),
                request=request,
            )
        except Exception as exc:
            return Response({"detail": str(exc)}, status=400)
        return Response({"id": str(item.id)}, status=201)


class PaymentCreateView(APIView):
    permission_classes = [BillingAccess]

    def post(self, request):
        try:
            pay = record_payment(
                clinic=request.clinic,
                actor=request.user,
                invoice_id=request.data["invoice_id"],
                amount=request.data["amount"],
                method=request.data.get("method", "cash"),
                reference=request.data.get("reference", ""),
                idempotency_key=request.data["idempotency_key"],
                request=request,
            )
        except Exception as exc:
            return Response({"detail": str(exc)}, status=400)
        return Response({"id": str(pay.id), "amount": str(pay.amount)}, status=201)


class RefundCreateView(APIView):
    permission_classes = [BillingAccess]

    def post(self, request):
        try:
            ref = record_refund(
                clinic=request.clinic,
                actor=request.user,
                payment_id=request.data["payment_id"],
                amount=request.data["amount"],
                reason=request.data.get("reason", ""),
                idempotency_key=request.data["idempotency_key"],
                request=request,
            )
        except Exception as exc:
            return Response({"detail": str(exc)}, status=400)
        return Response({"id": str(ref.id), "amount": str(ref.amount)}, status=201)


class BillingSummaryView(APIView):
    permission_classes = [BillingAccess]

    def get(self, request):
        set_clinic_context(request.clinic.id)
        invoice_id = request.query_params.get("invoice")
        inv = Invoice.objects.filter(clinic=request.clinic, id=invoice_id).first()
        if not inv:
            return Response({"detail": "invoice required"}, status=400)
        return Response(reconcile_invoice(inv))
