from __future__ import annotations

from io import BytesIO

from django.db import transaction
from django.utils import timezone

from apps.accounts.services import client_ip
from apps.audit.services import log_event
from apps.clinics.models import NumberSequence, Role
from apps.core.db import set_clinic_context
from apps.files.models import Document
from apps.files.services import store_document
from apps.medical_records.models import PatientAllergy
from apps.prescriptions.models import Prescription, PrescriptionItem, PrescriptionStatus
from django.core.files.uploadedfile import SimpleUploadedFile


class RxError(Exception):
    pass


def _next_rx_number(*, clinic, actor) -> str:
    set_clinic_context(clinic.id)
    seq, _ = NumberSequence.objects.select_for_update().get_or_create(
        clinic=clinic,
        kind="prescription",
        period="",
        defaults={"last_value": 0, "created_by": actor},
    )
    seq.last_value += 1
    seq.save(update_fields=["last_value", "updated_at"])
    return f"{clinic.code}-RX-{seq.last_value:05d}"


def allergy_warnings_for_items(*, clinic, patient, items: list[dict]) -> list[str]:
    allergies = list(
        PatientAllergy.objects.filter(clinic=clinic, patient=patient, is_active=True)
    )
    warnings = []
    for item in items:
        name = (item.get("drug_name") or "").lower()
        for allergy in allergies:
            substance = allergy.substance.lower()
            if substance and substance in name:
                warnings.append(
                    f"Possible allergy match (decision support only, not a medical check): "
                    f"'{allergy.substance}' ~ '{item.get('drug_name')}'"
                )
    return warnings


@transaction.atomic
def create_draft_prescription(
    *, clinic, actor, encounter, patient, doctor, items, notes="", clinic_roles=None, request=None
) -> Prescription:
    set_clinic_context(clinic.id)
    if Role.DOCTOR not in (clinic_roles or ()):
        raise RxError("Only a doctor may create prescriptions.")
    rx = Prescription.objects.create(
        clinic=clinic,
        created_by=actor,
        encounter=encounter,
        patient=patient,
        doctor=doctor,
        number=_next_rx_number(clinic=clinic, actor=actor),
        status=PrescriptionStatus.DRAFT,
        notes=notes,
    )
    for item in items:
        PrescriptionItem.objects.create(
            clinic=clinic,
            created_by=actor,
            prescription=rx,
            drug_name=item["drug_name"],
            dose=item.get("dose", ""),
            frequency=item.get("frequency", ""),
            route=item.get("route", ""),
            days=item.get("days", 1),
            quantity=item.get("quantity", 1),
            instructions=item.get("instructions", ""),
        )
    log_event(
        action="prescription.create",
        actor=actor,
        clinic=clinic,
        entity_type="prescription",
        entity_id=str(rx.id),
        ip=client_ip(request) if request else None,
        metadata={"number": rx.number},
    )
    return rx


@transaction.atomic
def issue_prescription(
    *, clinic, actor, prescription_id, acknowledge_allergy_warnings=False, clinic_roles=None, request=None
) -> Prescription:
    set_clinic_context(clinic.id)
    if Role.DOCTOR not in (clinic_roles or ()):
        raise RxError("Only a doctor may issue prescriptions.")
    rx = Prescription.objects.select_for_update().filter(clinic=clinic, id=prescription_id).first()
    if rx is None:
        raise Prescription.DoesNotExist
    if rx.status != PrescriptionStatus.DRAFT:
        raise RxError("Only draft prescriptions can be issued.")
    items = list(rx.items.values("drug_name"))
    warnings = allergy_warnings_for_items(clinic=clinic, patient=rx.patient, items=items)
    if warnings and not acknowledge_allergy_warnings:
        raise RxError(
            "Allergy warnings present (decision support). "
            "Re-submit with acknowledge_allergy_warnings=true to continue."
        )
    rx.status = PrescriptionStatus.ISSUED
    rx.issued_at = timezone.now()
    rx.allergy_warnings = warnings
    rx.allergy_ack = bool(warnings) and acknowledge_allergy_warnings
    rx.save()
    log_event(
        action="prescription.issue",
        actor=actor,
        clinic=clinic,
        entity_type="prescription",
        entity_id=str(rx.id),
        ip=client_ip(request) if request else None,
        metadata={"warnings": len(warnings), "acked": rx.allergy_ack},
    )
    return rx


@transaction.atomic
def revise_prescription(*, clinic, actor, prescription_id, items, clinic_roles=None, request=None):
    set_clinic_context(clinic.id)
    if Role.DOCTOR not in (clinic_roles or ()):
        raise RxError("Only a doctor may revise prescriptions.")
    old = Prescription.objects.select_for_update().filter(clinic=clinic, id=prescription_id).first()
    if old is None:
        raise Prescription.DoesNotExist
    if old.status != PrescriptionStatus.ISSUED:
        raise RxError("Only issued prescriptions can be revised.")
    old.status = PrescriptionStatus.SUPERSEDED
    old.save(update_fields=["status", "updated_at"])
    new = create_draft_prescription(
        clinic=clinic,
        actor=actor,
        encounter=old.encounter,
        patient=old.patient,
        doctor=old.doctor,
        items=items,
        notes=old.notes,
        clinic_roles=clinic_roles,
        request=request,
    )
    new.supersedes = old
    new.save(update_fields=["supersedes", "updated_at"])
    return issue_prescription(
        clinic=clinic,
        actor=actor,
        prescription_id=new.id,
        acknowledge_allergy_warnings=True,
        clinic_roles=clinic_roles,
        request=request,
    )


@transaction.atomic
def cancel_prescription(*, clinic, actor, prescription_id, clinic_roles=None, request=None):
    set_clinic_context(clinic.id)
    if Role.DOCTOR not in (clinic_roles or ()):
        raise RxError("Only a doctor may cancel prescriptions.")
    rx = Prescription.objects.select_for_update().filter(clinic=clinic, id=prescription_id).first()
    if rx is None:
        raise Prescription.DoesNotExist
    if rx.status not in {PrescriptionStatus.DRAFT, PrescriptionStatus.ISSUED}:
        raise RxError("Cannot cancel this prescription.")
    rx.status = PrescriptionStatus.CANCELLED
    rx.save(update_fields=["status", "updated_at"])
    return rx


def render_prescription_pdf_bytes(rx: Prescription) -> bytes:
    """Simple PDF via ReportLab (WeasyPrint avoided for Windows deps)."""
    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.pdfgen import canvas
    except ImportError as exc:
        raise RxError("reportlab is required for prescription PDFs") from exc
    buf = BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    c.setFont("Helvetica", 12)
    y = 800
    c.drawString(50, y, f"Prescription {rx.number}")
    y -= 20
    c.drawString(50, y, f"Patient: {rx.patient.full_name}  MRN: {rx.patient.mrn}")
    y -= 20
    c.drawString(50, y, f"Doctor: {rx.doctor}")
    y -= 30
    for item in rx.items.all():
        c.drawString(
            50,
            y,
            f"- {item.drug_name} {item.dose} {item.frequency} x{item.days}d",
        )
        y -= 18
    c.showPage()
    c.save()
    return buf.getvalue()


@transaction.atomic
def generate_prescription_pdf(*, clinic, actor, prescription_id, request=None) -> Document:
    set_clinic_context(clinic.id)
    rx = Prescription.objects.filter(clinic=clinic, id=prescription_id).prefetch_related("items").first()
    if rx is None:
        raise Prescription.DoesNotExist
    if rx.status not in {PrescriptionStatus.ISSUED, PrescriptionStatus.SUPERSEDED}:
        raise RxError("PDF only for issued/superseded prescriptions.")
    pdf = render_prescription_pdf_bytes(rx)
    upload = SimpleUploadedFile(f"{rx.number}.pdf", pdf, content_type="application/pdf")
    return store_document(
        clinic=clinic,
        actor=actor,
        patient=rx.patient,
        upload=upload,
        kind=Document.Kind.PRESCRIPTION_PDF,
        request=request,
    )


def assert_no_ai_prescription_path():
    """Guardrail test helper: AI must never create/issue prescriptions."""
    import apps.ai_assistant.services as ai_services  # noqa: F401

    forbidden = {"create_draft_prescription", "issue_prescription", "revise_prescription"}
    exposed = {name for name in dir(ai_services) if not name.startswith("_")}
    return forbidden.isdisjoint(exposed)
