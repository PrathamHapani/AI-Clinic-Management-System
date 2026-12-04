from __future__ import annotations

from django.db import transaction
from django.utils import timezone

from apps.accounts.services import client_ip
from apps.ai_assistant.models import AIOutput, AIRequest, AIRequestStatus, ReviewStatus
from apps.ai_assistant.providers import SYSTEM_PROMPTS, deidentify, get_ai_provider
from apps.audit.services import log_event
from apps.core.db import set_clinic_context
from apps.core.services import has_permission
from apps.patient_portal.models import ConsentRecord


class AIError(Exception):
    pass


RATE_LIMIT_PER_CLINIC_HOUR = 60


def _guard(*, clinic, actor, clinic_roles, code: str, patient=None):
    if not clinic.ai_enabled:
        raise AIError("AI is disabled for this clinic.")
    if not has_permission(
        user=actor, clinic=clinic, clinic_roles=clinic_roles, code=code
    ):
        raise AIError("Permission denied.")
    if patient is not None:
        withdrawn = ConsentRecord.objects.filter(
            clinic=clinic,
            patient=patient,
            purpose="ai_assistance",
            withdrawn_at__isnull=False,
        ).exists()
        # If an explicit grant exists and was withdrawn, refuse
        granted = ConsentRecord.objects.filter(
            clinic=clinic, patient=patient, purpose="ai_assistance"
        ).exists()
        if granted and withdrawn:
            latest = (
                ConsentRecord.objects.filter(
                    clinic=clinic, patient=patient, purpose="ai_assistance"
                )
                .order_by("-granted_at")
                .first()
            )
            if latest and latest.withdrawn_at:
                raise AIError("Patient consent required for AI assistance.")


def _rate_ok(clinic) -> bool:
    from datetime import timedelta

    since = timezone.now() - timedelta(hours=1)
    count = AIRequest.objects.filter(clinic=clinic, created_at__gte=since).count()
    return count < RATE_LIMIT_PER_CLINIC_HOUR


@transaction.atomic
def draft_notes(
    *,
    clinic,
    actor,
    clinic_roles,
    source_text: str,
    patient=None,
    request=None,
) -> AIOutput:
    set_clinic_context(clinic.id)
    _guard(
        clinic=clinic,
        actor=actor,
        clinic_roles=clinic_roles,
        code="ai.manage",
        patient=patient,
    )
    if not _rate_ok(clinic):
        raise AIError("Clinic AI rate limit exceeded.")
    names = [patient.full_name] if patient else []
    clean = deidentify(source_text, names=names)
    # Injection text is treated as untrusted content only — no tools/writes here.
    provider = get_ai_provider()
    draft, in_tok, out_tok = provider.complete(
        system=SYSTEM_PROMPTS["notes_draft"], user_content=clean
    )
    req = AIRequest.objects.create(
        clinic=clinic,
        created_by=actor,
        user=actor,
        patient=patient,
        feature="notes_draft",
        provider=provider.name,
        model_name=provider.model_name,
        prompt_version="notes_draft_v1",
        input_tokens=in_tok,
        output_tokens=out_tok,
        status=AIRequestStatus.SUCCEEDED,
    )
    output = AIOutput.objects.create(
        clinic=clinic,
        created_by=actor,
        request=req,
        draft_text=draft,
        review_status=ReviewStatus.PENDING,
    )
    log_event(
        action="ai.draft_created",
        actor=actor,
        clinic=clinic,
        entity_type="ai_output",
        entity_id=str(output.id),
        ip=client_ip(request) if request else None,
        metadata={"feature": "notes_draft", "tokens_in": in_tok, "tokens_out": out_tok},
    )
    return output


@transaction.atomic
def approve_output(*, clinic, actor, output_id, final_text: str = "", request=None) -> AIOutput:
    """Clinician approval only — does not auto-sign EMR or issue prescriptions."""
    set_clinic_context(clinic.id)
    output = AIOutput.objects.select_for_update().get(clinic=clinic, id=output_id)
    if output.review_status != ReviewStatus.PENDING:
        raise AIError("Output already reviewed.")
    output.final_text = final_text or output.draft_text
    output.review_status = ReviewStatus.APPROVED
    output.reviewed_by = actor
    output.reviewed_at = timezone.now()
    output.save()
    log_event(
        action="ai.draft_approved",
        actor=actor,
        clinic=clinic,
        entity_type="ai_output",
        entity_id=str(output.id),
        ip=client_ip(request) if request else None,
    )
    return output


@transaction.atomic
def reject_output(*, clinic, actor, output_id, request=None) -> AIOutput:
    set_clinic_context(clinic.id)
    output = AIOutput.objects.select_for_update().get(clinic=clinic, id=output_id)
    output.review_status = ReviewStatus.REJECTED
    output.reviewed_by = actor
    output.reviewed_at = timezone.now()
    output.save()
    log_event(
        action="ai.draft_rejected",
        actor=actor,
        clinic=clinic,
        entity_type="ai_output",
        entity_id=str(output.id),
        ip=client_ip(request) if request else None,
    )
    return output


def draft_summary_stub(*, text: str) -> str:
    """Legacy stub kept for older callers."""
    return f"[ai-draft] {text[:200]}"


def transcribe_audio_stub(*, audio_path: str) -> str:
    """Interface for voice-to-text. Real Whisper/cloud wired later."""
    return "[transcript-stub] audio received; no cloud call in default config"


def analytics_insight(*, clinic, aggregates: dict) -> str:
    """Aggregates only; apply small-group suppression before calling."""
    safe = {k: v for k, v in aggregates.items()}
    return f"[ai-analytics] {safe}"
