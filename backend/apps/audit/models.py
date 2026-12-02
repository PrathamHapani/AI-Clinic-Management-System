from __future__ import annotations

from django.conf import settings
from django.db import models

from apps.core.models import UUIDModel


class AuditEvent(UUIDModel):
    """
    Append-only security / access log.
    Never store passwords, tokens, or full medical text in metadata.
    """

    clinic = models.ForeignKey(
        "clinics.Clinic",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="audit_events",
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="audit_events",
    )
    action = models.CharField(max_length=64, db_index=True)
    entity_type = models.CharField(max_length=64, blank=True, default="")
    entity_id = models.CharField(max_length=64, blank=True, default="")
    ip = models.GenericIPAddressField(null=True, blank=True)
    at = models.DateTimeField(auto_now_add=True)
    metadata = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["-at"]
        indexes = [
            models.Index(fields=["clinic", "at"], name="audit_clinic_at_idx"),
        ]

    def __str__(self):
        return f"{self.action} @ {self.at}"

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise RuntimeError("AuditEvent rows are append-only.")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise RuntimeError("AuditEvent rows are append-only.")
