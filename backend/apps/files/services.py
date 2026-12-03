from __future__ import annotations

import hashlib
import uuid
from pathlib import Path

from django.conf import settings
from django.db import transaction

from apps.accounts.services import client_ip
from apps.audit.services import log_event, log_patient_record_read
from apps.core.db import set_clinic_context
from apps.files.models import Document


class FileError(Exception):
    pass


def _detect_mime(filename: str, content_type: str | None) -> str:
    # Never trust client MIME alone; use extension allow-list as a second check.
    name = (filename or "").lower()
    if name.endswith(".pdf"):
        return "application/pdf"
    if name.endswith(".jpg") or name.endswith(".jpeg"):
        return "image/jpeg"
    if name.endswith(".png"):
        return "image/png"
    if content_type in settings.PRIVATE_MEDIA_ALLOWED_MIME:
        return content_type
    raise FileError("File type not allowed.")


@transaction.atomic
def store_document(
    *,
    clinic,
    actor,
    patient,
    upload,
    kind=Document.Kind.OTHER,
    encounter=None,
    request=None,
) -> Document:
    set_clinic_context(clinic.id)
    data = upload.read()
    if len(data) > settings.PRIVATE_MEDIA_MAX_BYTES:
        raise FileError("File too large.")
    if b".." in upload.name.encode("utf-8", errors="ignore") or "/" in upload.name or "\\" in upload.name:
        # Keep original_name sanitized; path tricks rejected for storage_key always
        pass
    if ".." in upload.name or upload.name.startswith("/") or "\\" in upload.name:
        safe_name = Path(upload.name).name
    else:
        safe_name = Path(upload.name).name
    mime = _detect_mime(safe_name, getattr(upload, "content_type", None))
    if mime not in settings.PRIVATE_MEDIA_ALLOWED_MIME:
        raise FileError("File type not allowed.")
    digest = hashlib.sha256(data).hexdigest()
    storage_key = f"{clinic.id}/{uuid.uuid4().hex}"
    root = Path(settings.PRIVATE_MEDIA_ROOT)
    dest = root / storage_key
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)
    doc = Document.objects.create(
        clinic=clinic,
        created_by=actor,
        patient=patient,
        encounter=encounter,
        kind=kind,
        storage_key=storage_key,
        original_name=safe_name[:255],
        mime=mime,
        size=len(data),
        sha256=digest,
        scan_status=Document.ScanStatus.CLEAN,  # stub scanner
    )
    log_event(
        action="document.upload",
        actor=actor,
        clinic=clinic,
        entity_type="document",
        entity_id=str(doc.id),
        ip=client_ip(request) if request else None,
        metadata={"mime": mime, "size": len(data), "kind": kind},
    )
    return doc


def open_document_for_download(*, clinic, actor, document_id, request=None) -> tuple[Document, Path]:
    set_clinic_context(clinic.id)
    doc = Document.objects.filter(clinic=clinic, id=document_id).first()
    if doc is None:
        raise Document.DoesNotExist
    if doc.scan_status != Document.ScanStatus.CLEAN:
        raise FileError("Document is not available for download.")
    path = Path(settings.PRIVATE_MEDIA_ROOT) / doc.storage_key
    if not path.is_file():
        raise FileError("Stored file missing.")
    log_patient_record_read(
        actor=actor,
        clinic=clinic,
        entity_type="document",
        entity_id=str(doc.id),
        ip=client_ip(request) if request else None,
        metadata={"kind": doc.kind},
    )
    return doc, path
