from django.conf import settings
from django.db import models

from apps.core.models import ClinicOwnedModel, TimeStampedModel


class NotificationTemplate(ClinicOwnedModel):
    key = models.CharField(max_length=64)
    channel = models.CharField(max_length=20)  # email, sms, whatsapp, console
    language = models.CharField(max_length=10, default="en")
    subject = models.CharField(max_length=200)
    body = models.TextField()
    version = models.PositiveSmallIntegerField(default=1)
    provider_template_id = models.CharField(max_length=100, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["clinic", "key", "channel", "language", "version"],
                name="notify_template_unique",
            ),
            models.UniqueConstraint(fields=["clinic", "id"], name="notify_template_clinic_id_uniq"),
        ]


class NotificationStatus(models.TextChoices):
    QUEUED = "queued", "Queued"
    SENDING = "sending", "Sending"
    SENT = "sent", "Sent"
    FAILED = "failed", "Failed"
    DEAD = "dead", "Dead letter"
    CANCELLED = "cancelled", "Cancelled"


class Notification(ClinicOwnedModel):
    recipient_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="notifications",
    )
    recipient_patient = models.ForeignKey(
        "patients.Patient",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="notifications",
    )
    channel = models.CharField(max_length=20)
    template = models.ForeignKey(
        NotificationTemplate, on_delete=models.PROTECT, null=True, blank=True
    )
    subject = models.CharField(max_length=200)
    body = models.TextField()
    context = models.JSONField(default=dict, blank=True)
    status = models.CharField(
        max_length=20, choices=NotificationStatus.choices, default=NotificationStatus.QUEUED
    )
    scheduled_at = models.DateTimeField()
    dedupe_key = models.CharField(max_length=120)
    attempt_count = models.PositiveSmallIntegerField(default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["clinic", "dedupe_key"], name="notify_dedupe_per_clinic"
            ),
            models.UniqueConstraint(fields=["clinic", "id"], name="notify_clinic_id_uniq"),
        ]
        indexes = [models.Index(fields=["clinic", "status", "scheduled_at"])]


class DeliveryAttempt(TimeStampedModel):
    notification = models.ForeignKey(
        Notification, on_delete=models.PROTECT, related_name="attempts"
    )
    clinic = models.ForeignKey("clinics.Clinic", on_delete=models.PROTECT)
    provider = models.CharField(max_length=40)
    status = models.CharField(max_length=20)
    response_code = models.CharField(max_length=40, blank=True)
    detail = models.CharField(max_length=255, blank=True)


class ChannelPreference(ClinicOwnedModel):
    patient = models.ForeignKey(
        "patients.Patient", on_delete=models.PROTECT, related_name="channel_preferences"
    )
    channel = models.CharField(max_length=20)
    opted_in_at = models.DateTimeField(null=True, blank=True)
    opted_out_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["clinic", "patient", "channel"], name="notify_pref_unique"
            ),
            models.UniqueConstraint(fields=["clinic", "id"], name="notify_pref_clinic_id_uniq"),
        ]
