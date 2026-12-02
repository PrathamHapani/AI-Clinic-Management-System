from __future__ import annotations

from typing import Any

from apps.audit.models import AuditEvent

# Keys that must never appear in metadata (defense in depth).
_BLOCKED_METADATA_KEYS = frozenset(
    {
        "password",
        "current_password",
        "new_password",
        "token",
        "access_token",
        "refresh_token",
        "secret",
        "totp",
        "otp",
        "recovery_code",
        "recovery_codes",
        "csrf",
        "authorization",
        "clinical_note",
        "notes",
        "prescription_text",
    }
)


def _scrub_metadata(metadata: dict[str, Any] | None) -> dict[str, Any]:
    if not metadata:
        return {}
    clean = {}
    for key, value in metadata.items():
        if key.lower() in _BLOCKED_METADATA_KEYS:
            continue
        if isinstance(value, dict):
            clean[key] = _scrub_metadata(value)
        else:
            clean[key] = value
    return clean


def log_event(
    *,
    action: str,
    actor=None,
    clinic=None,
    entity_type: str = "",
    entity_id: str = "",
    ip: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> AuditEvent:
    """
    Single write path for audit rows. Call from services / handlers only.
    """
    return AuditEvent.objects.create(
        action=action,
        actor=actor if getattr(actor, "is_authenticated", False) else None,
        clinic=clinic,
        entity_type=entity_type or "",
        entity_id=str(entity_id) if entity_id else "",
        ip=ip,
        metadata=_scrub_metadata(metadata),
    )


def log_patient_record_read(
    *,
    actor,
    clinic,
    entity_type: str,
    entity_id: str,
    ip: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> AuditEvent:
    """Helper for later clinical modules — READ access to patient-linked records."""
    return log_event(
        action="patient_record.read",
        actor=actor,
        clinic=clinic,
        entity_type=entity_type,
        entity_id=entity_id,
        ip=ip,
        metadata=metadata,
    )
