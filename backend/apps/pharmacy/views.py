from rest_framework.response import Response
from rest_framework.views import APIView

from apps.billing.models import Invoice
from apps.core.permissions import IsClinicMember
from apps.core.services import has_permission
from apps.patients.models import Patient
from apps.pharmacy.services import PharmacyError, dispense_items


class PharmacyAccess(IsClinicMember):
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
            for c in ("pharmacy.manage", "pharmacy.view")
        )


class DispenseCreateView(APIView):
    permission_classes = [PharmacyAccess]

    def post(self, request):
        patient = None
        if request.data.get("patient_id"):
            patient = Patient.objects.filter(
                clinic=request.clinic, id=request.data["patient_id"]
            ).first()
        invoice = None
        if request.data.get("invoice_id"):
            invoice = Invoice.objects.filter(
                clinic=request.clinic, id=request.data["invoice_id"]
            ).first()
        try:
            disp = dispense_items(
                clinic=request.clinic,
                actor=request.user,
                patient=patient,
                lines=request.data.get("lines") or [],
                invoice=invoice,
                request=request,
            )
        except (PharmacyError, Exception) as exc:
            return Response({"detail": str(exc)}, status=400)
        return Response({"id": str(disp.id)}, status=201)
