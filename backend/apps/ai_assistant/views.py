from rest_framework.response import Response
from rest_framework.views import APIView

from apps.ai_assistant.services import (
    AIError,
    approve_output,
    draft_notes,
    reject_output,
    transcribe_audio_stub,
)
from apps.core.permissions import IsClinicMember
from apps.core.services import has_permission
from apps.patients.models import Patient


class AIAccess(IsClinicMember):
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
            for c in ("ai.manage", "ai.view_limited")
        )


class NotesDraftView(APIView):
    permission_classes = [AIAccess]

    def post(self, request):
        patient = None
        pid = request.data.get("patient_id")
        if pid:
            patient = Patient.objects.filter(clinic=request.clinic, id=pid).first()
        try:
            out = draft_notes(
                clinic=request.clinic,
                actor=request.user,
                clinic_roles=request.clinic_roles,
                source_text=request.data.get("text", ""),
                patient=patient,
                request=request,
            )
        except AIError as exc:
            return Response({"detail": str(exc)}, status=403)
        return Response(
            {"id": str(out.id), "draft_text": out.draft_text, "status": out.review_status},
            status=201,
        )


class OutputApproveView(APIView):
    permission_classes = [AIAccess]

    def post(self, request, output_id):
        try:
            out = approve_output(
                clinic=request.clinic,
                actor=request.user,
                output_id=output_id,
                final_text=request.data.get("final_text", ""),
                request=request,
            )
        except AIError as exc:
            return Response({"detail": str(exc)}, status=400)
        return Response({"id": str(out.id), "status": out.review_status})


class OutputRejectView(APIView):
    permission_classes = [AIAccess]

    def post(self, request, output_id):
        try:
            out = reject_output(
                clinic=request.clinic,
                actor=request.user,
                output_id=output_id,
                request=request,
            )
        except AIError as exc:
            return Response({"detail": str(exc)}, status=400)
        return Response({"id": str(out.id), "status": out.review_status})


class TranscribeView(APIView):
    permission_classes = [AIAccess]

    def post(self, request):
        if not request.clinic.ai_enabled:
            return Response({"detail": "AI is disabled for this clinic."}, status=403)
        text = transcribe_audio_stub(audio_path=request.data.get("audio_path", ""))
        return Response({"transcript": text})
