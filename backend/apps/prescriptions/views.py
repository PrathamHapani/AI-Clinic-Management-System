from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.db import set_clinic_context
from apps.core.permissions import IsClinicMember
from apps.core.services import has_permission
from apps.doctors.models import DoctorProfile
from apps.medical_records.models import Encounter
from apps.patients.models import Patient
from apps.prescriptions.models import Prescription
from apps.prescriptions.services import (
    RxError,
    cancel_prescription,
    create_draft_prescription,
    generate_prescription_pdf,
    issue_prescription,
    revise_prescription,
)


class RxPermission(IsClinicMember):
    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False
        codes = (
            "prescriptions.manage",
            "prescriptions.view",
            "prescriptions.view_limited",
            "prescriptions.view_own",
        )
        return any(
            has_permission(
                user=request.user,
                clinic=request.clinic,
                clinic_roles=request.clinic_roles,
                code=c,
            )
            for c in codes
        )


class PrescriptionListCreateView(APIView):
    permission_classes = [RxPermission]

    def get(self, request):
        from apps.core.list_helpers import paginated_response

        set_clinic_context(request.clinic.id)
        qs = (
            Prescription.objects.filter(clinic=request.clinic)
            .select_related("patient", "doctor")
            .order_by("-created_at")
        )
        return paginated_response(
            request=request,
            view=self,
            queryset=qs,
            serialize_many=lambda page: [
                {
                    "id": str(p.id),
                    "number": p.number,
                    "status": p.status,
                    "patient": str(p.patient_id),
                    "issued_at": p.issued_at,
                }
                for p in page
            ],
        )

    def post(self, request):
        if not has_permission(
            user=request.user,
            clinic=request.clinic,
            clinic_roles=request.clinic_roles,
            code="prescriptions.manage",
        ):
            return Response({"detail": "Forbidden"}, status=403)
        set_clinic_context(request.clinic.id)
        encounter = Encounter.objects.filter(
            clinic=request.clinic, id=request.data.get("encounter_id")
        ).first()
        patient = Patient.objects.filter(
            clinic=request.clinic, id=request.data.get("patient_id")
        ).first()
        doctor = DoctorProfile.objects.filter(
            clinic=request.clinic, id=request.data.get("doctor_id")
        ).first()
        items = request.data.get("items") or []
        if not encounter or not patient or not doctor or not items:
            return Response({"detail": "encounter_id, patient_id, doctor_id, items required"}, status=400)
        try:
            rx = create_draft_prescription(
                clinic=request.clinic,
                actor=request.user,
                encounter=encounter,
                patient=patient,
                doctor=doctor,
                items=items,
                notes=request.data.get("notes", ""),
                clinic_roles=request.clinic_roles,
                request=request,
            )
        except RxError as exc:
            return Response({"detail": str(exc)}, status=400)
        return Response({"id": str(rx.id), "number": rx.number, "status": rx.status}, status=201)


class PrescriptionIssueView(APIView):
    permission_classes = [RxPermission]

    def post(self, request, prescription_id):
        try:
            rx = issue_prescription(
                clinic=request.clinic,
                actor=request.user,
                prescription_id=prescription_id,
                acknowledge_allergy_warnings=bool(
                    request.data.get("acknowledge_allergy_warnings")
                ),
                clinic_roles=request.clinic_roles,
                request=request,
            )
        except Prescription.DoesNotExist:
            return Response({"detail": "Not found"}, status=404)
        except RxError as exc:
            return Response({"detail": str(exc)}, status=400)
        return Response(
            {
                "id": str(rx.id),
                "status": rx.status,
                "allergy_warnings": rx.allergy_warnings,
                "allergy_ack": rx.allergy_ack,
            }
        )


class PrescriptionReviseView(APIView):
    permission_classes = [RxPermission]

    def post(self, request, prescription_id):
        items = request.data.get("items") or []
        try:
            rx = revise_prescription(
                clinic=request.clinic,
                actor=request.user,
                prescription_id=prescription_id,
                items=items,
                clinic_roles=request.clinic_roles,
                request=request,
            )
        except Prescription.DoesNotExist:
            return Response({"detail": "Not found"}, status=404)
        except RxError as exc:
            return Response({"detail": str(exc)}, status=400)
        return Response({"id": str(rx.id), "number": rx.number, "status": rx.status})


class PrescriptionCancelView(APIView):
    permission_classes = [RxPermission]

    def post(self, request, prescription_id):
        try:
            rx = cancel_prescription(
                clinic=request.clinic,
                actor=request.user,
                prescription_id=prescription_id,
                clinic_roles=request.clinic_roles,
                request=request,
            )
        except Prescription.DoesNotExist:
            return Response({"detail": "Not found"}, status=404)
        except RxError as exc:
            return Response({"detail": str(exc)}, status=400)
        return Response({"id": str(rx.id), "status": rx.status})


class PrescriptionPdfView(APIView):
    permission_classes = [RxPermission]

    def post(self, request, prescription_id):
        try:
            doc = generate_prescription_pdf(
                clinic=request.clinic,
                actor=request.user,
                prescription_id=prescription_id,
                request=request,
            )
        except Prescription.DoesNotExist:
            return Response({"detail": "Not found"}, status=404)
        except RxError as exc:
            return Response({"detail": str(exc)}, status=400)
        return Response({"document_id": str(doc.id), "storage_key": doc.storage_key})
