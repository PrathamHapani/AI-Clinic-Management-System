from __future__ import annotations

from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.audit.services import log_event, log_patient_record_read
from apps.billing.models import Invoice
from apps.core.db import set_clinic_context
from apps.laboratory.models import LabOrderStatus, LabResult
from apps.patient_portal.models import DataRequestType
from apps.patient_portal.services import (
    PortalError,
    assert_patient_access,
    confirm_verification,
    create_data_request,
    linked_patients,
    register_portal_user,
    start_verification,
    withdraw_consent,
)
from apps.prescriptions.models import Prescription


class PortalRegisterView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        user = register_portal_user(
            email=request.data.get("email", ""),
            full_name=request.data.get("full_name", ""),
            password=request.data.get("password", "ChangeMe123!"),
        )
        return Response({"id": str(user.id)}, status=201)


class PortalVerifyStartView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        clinic_id = request.headers.get("X-Clinic-ID") or request.data.get("clinic_id")
        from apps.clinics.models import Clinic

        clinic = Clinic.objects.filter(id=clinic_id, is_active=True).first()
        if clinic is None:
            return Response({"detail": "If the details match our records, a verification code was sent."})
        msg, challenge = start_verification(
            clinic=clinic,
            user=request.user,
            phone=request.data.get("phone", ""),
            mrn=request.data.get("mrn", ""),
            request=request,
        )
        payload = {"detail": msg, "challenge_id": str(challenge.id)}
        # Expose code only under DEBUG/test via attribute for unit tests — never in API by default
        return Response(payload)


class PortalVerifyConfirmView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        from apps.clinics.models import Clinic

        clinic = Clinic.objects.filter(id=request.data.get("clinic_id")).first()
        if clinic is None:
            return Response({"detail": "If the details match our records, a verification code was sent."}, status=400)
        try:
            access = confirm_verification(
                clinic=clinic,
                user=request.user,
                challenge_id=request.data.get("challenge_id"),
                code=request.data.get("code", ""),
                relationship=request.data.get("relationship", "self"),
                request=request,
            )
        except PortalError as exc:
            return Response({"detail": str(exc)}, status=400)
        return Response({"access_id": str(access.id), "patient_id": str(access.patient_id)})


class PortalMeView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        links = linked_patients(user=request.user)
        return Response(
            {
                "user_id": str(request.user.id),
                "email": request.user.email,
                "patients": [
                    {
                        "patient_id": str(a.patient_id),
                        "clinic_id": str(a.clinic_id),
                        "relationship": a.relationship,
                        "full_name": a.patient.full_name,
                    }
                    for a in links
                ],
            }
        )


class PortalPatientDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, patient_id):
        try:
            access = assert_patient_access(user=request.user, patient_id=patient_id)
        except PortalError:
            return Response({"detail": "Not found."}, status=404)
        set_clinic_context(access.clinic_id)
        p = access.patient
        from apps.accounts.services import client_ip

        log_patient_record_read(
            clinic=access.clinic,
            actor=request.user,
            entity_type="patient",
            entity_id=str(p.id),
            ip=client_ip(request),
        )
        return Response(
            {
                "id": str(p.id),
                "mrn": p.mrn,
                "full_name": p.full_name,
                "phone": p.phone,
                "email": p.email,
            }
        )


class PortalPrescriptionsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, patient_id):
        try:
            access = assert_patient_access(user=request.user, patient_id=patient_id)
        except PortalError:
            return Response({"detail": "Not found."}, status=404)
        set_clinic_context(access.clinic_id)
        qs = Prescription.objects.filter(
            clinic=access.clinic, patient_id=patient_id, status="issued"
        )
        log_event(
            action="portal.prescriptions_read",
            actor=request.user,
            clinic=access.clinic,
            entity_type="patient",
            entity_id=str(patient_id),
        )
        return Response([{"id": str(p.id), "number": p.number, "status": p.status} for p in qs])


class PortalLabReportsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, patient_id):
        try:
            access = assert_patient_access(user=request.user, patient_id=patient_id)
        except PortalError:
            return Response({"detail": "Not found."}, status=404)
        set_clinic_context(access.clinic_id)
        qs = LabResult.objects.filter(
            clinic=access.clinic,
            order_item__order__patient_id=patient_id,
            verified_at__isnull=False,
            order_item__order__status=LabOrderStatus.VERIFIED,
        ).select_related("parameter")
        log_event(
            action="portal.lab_read",
            actor=request.user,
            clinic=access.clinic,
            entity_type="patient",
            entity_id=str(patient_id),
        )
        return Response(
            [
                {
                    "id": str(r.id),
                    "parameter": r.parameter.name,
                    "value": str(r.value),
                    "flag": r.flag,
                }
                for r in qs
            ]
        )


class PortalInvoicesView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, patient_id):
        try:
            access = assert_patient_access(user=request.user, patient_id=patient_id)
        except PortalError:
            return Response({"detail": "Not found."}, status=404)
        set_clinic_context(access.clinic_id)
        qs = Invoice.objects.filter(clinic=access.clinic, patient_id=patient_id).exclude(
            status="draft"
        )
        return Response(
            [{"id": str(i.id), "number": i.number, "status": i.status, "total": str(i.total)} for i in qs]
        )


class PortalDataRequestView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        try:
            row = create_data_request(
                user=request.user,
                patient_id=request.data.get("patient_id"),
                request_type=request.data.get("request_type", DataRequestType.ACCESS),
                detail=request.data.get("detail", ""),
                request=request,
            )
        except PortalError as exc:
            return Response({"detail": str(exc)}, status=404)
        return Response({"id": str(row.id), "status": row.status}, status=201)


class PortalConsentWithdrawView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        try:
            row = withdraw_consent(
                user=request.user,
                patient_id=request.data.get("patient_id"),
                purpose=request.data.get("purpose", "care"),
                request=request,
            )
        except PortalError as exc:
            return Response({"detail": str(exc)}, status=404)
        return Response({"id": str(row.id), "withdrawn_at": row.withdrawn_at.isoformat()})
