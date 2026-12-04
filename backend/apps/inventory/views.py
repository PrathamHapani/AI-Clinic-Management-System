from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.db import set_clinic_context
from apps.core.permissions import IsClinicMember
from apps.core.services import has_permission
from apps.inventory.models import Item, PurchaseOrder, PurchaseOrderItem, Supplier
from apps.inventory.services import expiring_within, low_stock, receive_purchase_order


class InvAccess(IsClinicMember):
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
            for c in ("inventory.manage", "inventory.view", "pharmacy.manage", "pharmacy.view")
        )


class ItemListCreateView(APIView):
    permission_classes = [InvAccess]

    def get(self, request):
        from apps.core.list_helpers import paginated_response

        set_clinic_context(request.clinic.id)
        qs = Item.objects.filter(clinic=request.clinic).order_by("sku")
        return paginated_response(
            request=request,
            view=self,
            queryset=qs,
            serialize_many=lambda page: [
                {"id": str(i.id), "sku": i.sku, "name": i.name} for i in page
            ],
        )

    def post(self, request):
        set_clinic_context(request.clinic.id)
        item = Item.objects.create(
            clinic=request.clinic,
            created_by=request.user,
            sku=request.data["sku"],
            name=request.data["name"],
            generic_name=request.data.get("generic_name", ""),
            drug_schedule=request.data.get("drug_schedule", ""),
            requires_prescription=bool(request.data.get("requires_prescription", True)),
            reorder_level=request.data.get("reorder_level", 0),
            gst_rate=request.data.get("gst_rate", 0),
        )
        return Response({"id": str(item.id)}, status=201)


class SupplierListCreateView(APIView):
    permission_classes = [InvAccess]

    def get(self, request):
        set_clinic_context(request.clinic.id)
        return Response([{"id": str(s.id), "name": s.name} for s in Supplier.objects.filter(clinic=request.clinic)])

    def post(self, request):
        set_clinic_context(request.clinic.id)
        s = Supplier.objects.create(
            clinic=request.clinic, created_by=request.user, name=request.data["name"]
        )
        return Response({"id": str(s.id)}, status=201)


class PurchaseOrderCreateView(APIView):
    permission_classes = [InvAccess]

    def post(self, request):
        set_clinic_context(request.clinic.id)
        supplier = Supplier.objects.get(clinic=request.clinic, id=request.data["supplier_id"])
        po = PurchaseOrder.objects.create(
            clinic=request.clinic, created_by=request.user, supplier=supplier
        )
        for line in request.data.get("items") or []:
            PurchaseOrderItem.objects.create(
                clinic=request.clinic,
                created_by=request.user,
                purchase_order=po,
                item_id=line["item_id"],
                quantity=line["quantity"],
                unit_cost=line["unit_cost"],
                batch_no=line["batch_no"],
                expiry=line["expiry"],
                mrp=line.get("mrp", line["unit_cost"]),
            )
        return Response({"id": str(po.id)}, status=201)


class PurchaseOrderReceiveView(APIView):
    permission_classes = [InvAccess]

    def post(self, request, po_id):
        try:
            po = receive_purchase_order(
                clinic=request.clinic, actor=request.user, purchase_order_id=po_id
            )
        except Exception as exc:
            return Response({"detail": str(exc)}, status=400)
        return Response({"id": str(po.id), "status": po.status})


class LowStockView(APIView):
    permission_classes = [InvAccess]

    def get(self, request):
        set_clinic_context(request.clinic.id)
        return Response(low_stock(clinic=request.clinic))


class ExpiringView(APIView):
    permission_classes = [InvAccess]

    def get(self, request):
        set_clinic_context(request.clinic.id)
        days = int(request.query_params.get("days", 30))
        rows = expiring_within(clinic=request.clinic, days=days)
        return Response(
            [
                {"batch_id": str(b.id), "sku": b.item.sku, "expiry": b.expiry, "qty": str(b.qty_on_hand)}
                for b in rows
            ]
        )
