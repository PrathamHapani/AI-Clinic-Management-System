from __future__ import annotations

from django.http import FileResponse
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.appointments.models import Appointment
from apps.core.db import set_clinic_context
from apps.doctors.models import DoctorProfile
from apps.files.models import Document
from apps.files.services import FileError, open_document_for_download, store_document
from apps.medical_records.models import Encounter
from apps.medical_records.permissions import ClinicalAccessPermission
from apps.medical_records.selectors import patient_history
from apps.medical_records.serializers import (
    AddendumSerializer,
    DiagnosisSerializer,
    EncounterSerializer,
    EncounterUpdateSerializer,
    EncounterWriteSerializer,
    VitalSignSerializer,
)
from apps.medical_records.services import (
    EMRError,
    add_addendum,
    add_diagnosis,
    add_vitals,
    create_encounter,
    read_encounter,
    sign_encounter,
    update_draft_encounter,
)
from apps.patients.models import Patient
from apps.audit.services import log_patient_record_read
from apps.accounts.services import client_ip


class EncounterListCreateView(APIView):
    permission_classes = [ClinicalAccessPermission]

    def get(self, request):
        set_clinic_context(request.clinic.id)
        qs = Encounter.objects.filter(clinic=request.clinic).order_by("-created_at")
        return Response(EncounterSerializer(qs, many=True).data)

    def post(self, request):
        ser = EncounterWriteSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        data = ser.validated_data
        set_clinic_context(request.clinic.id)
        patient = Patient.objects.filter(clinic=request.clinic, id=data["patient_id"]).first()
        doctor = DoctorProfile.objects.filter(
            clinic=request.clinic, id=data["doctor_id"]
        ).first()
        appt = None
        if data.get("appointment_id"):
            appt = Appointment.objects.filter(
                clinic=request.clinic, id=data["appointment_id"]
            ).first()
        if not patient or not doctor:
            return Response({"detail": "Patient or doctor not found."}, status=404)
        try:
            enc = create_encounter(
                clinic=request.clinic,
                actor=request.user,
                patient=patient,
                doctor=doctor,
                appointment=appt,
                clinic_roles=request.clinic_roles,
                request=request,
                chief_complaint=data.get("chief_complaint", ""),
                examination=data.get("examination", ""),
                assessment=data.get("assessment", ""),
                plan=data.get("plan", ""),
            )
        except EMRError as exc:
            return Response({"detail": str(exc)}, status=400)
        return Response(EncounterSerializer(enc).data, status=201)


class EncounterDetailView(APIView):
    permission_classes = [ClinicalAccessPermission]

    def get(self, request, encounter_id):
        try:
            enc = read_encounter(
                clinic=request.clinic,
                actor=request.user,
                encounter_id=encounter_id,
                request=request,
            )
        except Encounter.DoesNotExist:
            return Response({"detail": "Not found."}, status=404)
        return Response(EncounterSerializer(enc).data)

    def patch(self, request, encounter_id):
        ser = EncounterUpdateSerializer(data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        try:
            enc = update_draft_encounter(
                clinic=request.clinic,
                actor=request.user,
                encounter_id=encounter_id,
                request=request,
                **ser.validated_data,
            )
        except Encounter.DoesNotExist:
            return Response({"detail": "Not found."}, status=404)
        except EMRError as exc:
            return Response({"detail": str(exc)}, status=400)
        return Response(EncounterSerializer(enc).data)


class EncounterSignView(APIView):
    permission_classes = [ClinicalAccessPermission]

    def post(self, request, encounter_id):
        try:
            enc = sign_encounter(
                clinic=request.clinic,
                actor=request.user,
                encounter_id=encounter_id,
                clinic_roles=request.clinic_roles,
                request=request,
            )
        except Encounter.DoesNotExist:
            return Response({"detail": "Not found."}, status=404)
        except EMRError as exc:
            return Response({"detail": str(exc)}, status=400)
        return Response(EncounterSerializer(enc).data)


class EncounterAddendumView(APIView):
    permission_classes = [ClinicalAccessPermission]

    def post(self, request, encounter_id):
        text = request.data.get("text", "")
        if not text:
            return Response({"detail": "text required"}, status=400)
        try:
            addendum = add_addendum(
                clinic=request.clinic,
                actor=request.user,
                encounter_id=encounter_id,
                text=text,
                request=request,
            )
        except Encounter.DoesNotExist:
            return Response({"detail": "Not found."}, status=404)
        except EMRError as exc:
            return Response({"detail": str(exc)}, status=400)
        return Response(AddendumSerializer(addendum).data, status=201)


class EncounterVitalsView(APIView):
    permission_classes = [ClinicalAccessPermission]
    clinical_action = "vitals"

    def post(self, request, encounter_id):
        ser = VitalSignSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        try:
            vital = add_vitals(
                clinic=request.clinic,
                actor=request.user,
                encounter_id=encounter_id,
                request=request,
                **ser.validated_data,
            )
        except Encounter.DoesNotExist:
            return Response({"detail": "Not found."}, status=404)
        except Exception as exc:
            return Response({"detail": str(exc)}, status=400)
        return Response(VitalSignSerializer(vital).data, status=201)


class EncounterDiagnosisView(APIView):
    permission_classes = [ClinicalAccessPermission]

    def post(self, request, encounter_id):
        ser = DiagnosisSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        try:
            dx = add_diagnosis(
                clinic=request.clinic,
                actor=request.user,
                encounter_id=encounter_id,
                request=request,
                **ser.validated_data,
            )
        except Encounter.DoesNotExist:
            return Response({"detail": "Not found."}, status=404)
        except EMRError as exc:
            return Response({"detail": str(exc)}, status=400)
        return Response(DiagnosisSerializer(dx).data, status=201)


class PatientHistoryView(APIView):
    permission_classes = [ClinicalAccessPermission]

    def get(self, request, patient_id):
        set_clinic_context(request.clinic.id)
        if not Patient.objects.filter(clinic=request.clinic, id=patient_id).exists():
            return Response({"detail": "Not found."}, status=404)
        log_patient_record_read(
            actor=request.user,
            clinic=request.clinic,
            entity_type="patient_history",
            entity_id=str(patient_id),
            ip=client_ip(request),
        )
        return Response(patient_history(clinic=request.clinic, patient_id=patient_id))


class DocumentUploadView(APIView):
    permission_classes = [ClinicalAccessPermission]

    def post(self, request):
        upload = request.FILES.get("file")
        patient_id = request.data.get("patient_id")
        if not upload or not patient_id:
            return Response({"detail": "file and patient_id required"}, status=400)
        set_clinic_context(request.clinic.id)
        patient = Patient.objects.filter(clinic=request.clinic, id=patient_id).first()
        if patient is None:
            return Response({"detail": "Patient not found."}, status=404)
        try:
            doc = store_document(
                clinic=request.clinic,
                actor=request.user,
                patient=patient,
                upload=upload,
                kind=request.data.get("kind", Document.Kind.OTHER),
                request=request,
            )
        except FileError as exc:
            return Response({"detail": str(exc)}, status=400)
        return Response(
            {"id": str(doc.id), "mime": doc.mime, "size": doc.size, "scan_status": doc.scan_status},
            status=201,
        )


class DocumentDownloadView(APIView):
    permission_classes = [ClinicalAccessPermission]

    def get(self, request, document_id):
        try:
            doc, path = open_document_for_download(
                clinic=request.clinic,
                actor=request.user,
                document_id=document_id,
                request=request,
            )
        except Document.DoesNotExist:
            return Response({"detail": "Not found."}, status=404)
        except FileError as exc:
            return Response({"detail": str(exc)}, status=400)
        return FileResponse(path.open("rb"), content_type=doc.mime, filename=doc.original_name or "file")
