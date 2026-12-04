from django.conf import settings
from django.db import models

from apps.core.models import ClinicOwnedModel


class AIRequestStatus(models.TextChoices):
    QUEUED = "queued", "Queued"
    RUNNING = "running", "Running"
    SUCCEEDED = "succeeded", "Succeeded"
    FAILED = "failed", "Failed"


class AIRequest(ClinicOwnedModel):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="ai_requests"
    )
    patient = models.ForeignKey(
        "patients.Patient",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="ai_requests",
    )
    feature = models.CharField(max_length=40)
    provider = models.CharField(max_length=40, default="fake")
    model_name = models.CharField(max_length=80, blank=True)
    prompt_version = models.CharField(max_length=20, default="v1")
    input_tokens = models.PositiveIntegerField(default=0)
    output_tokens = models.PositiveIntegerField(default=0)
    status = models.CharField(
        max_length=20, choices=AIRequestStatus.choices, default=AIRequestStatus.QUEUED
    )
    error = models.CharField(max_length=255, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["clinic", "id"], name="ai_request_clinic_id_uniq"),
        ]


class ReviewStatus(models.TextChoices):
    PENDING = "pending", "Pending"
    APPROVED = "approved", "Approved"
    REJECTED = "rejected", "Rejected"


class AIOutput(ClinicOwnedModel):
    request = models.ForeignKey(AIRequest, on_delete=models.PROTECT, related_name="outputs")
    draft_text = models.TextField()
    final_text = models.TextField(blank=True)
    review_status = models.CharField(
        max_length=20, choices=ReviewStatus.choices, default=ReviewStatus.PENDING
    )
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="ai_reviews",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["clinic", "id"], name="ai_output_clinic_id_uniq"),
        ]
