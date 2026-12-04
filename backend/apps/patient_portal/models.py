from django.conf import settings
from django.db import models
from django.db.models import Q

from apps.core.models import ClinicOwnedModel, TimeStampedModel


class Relationship(models.TextChoices):
    SELF = "self", "Self"
    PARENT = "parent", "Parent"
    GUARDIAN = "guardian", "Guardian"
    SPOUSE = "spouse", "Spouse"
    OTHER = "other", "Other"


class PortalAccess(TimeStampedModel):
    """
    Links a portal user to a patient. Not ClinicOwnedModel because a user may
    span clinics; clinic is still stored for RLS-style filtering in selectors.
    Confirm guardian/consent rules with a privacy lawyer before production.
    """

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="portal_links"
    )
    patient = models.ForeignKey(
        "patients.Patient", on_delete=models.PROTECT, related_name="portal_links"
    )
    clinic = models.ForeignKey(
        "clinics.Clinic", on_delete=models.PROTECT, related_name="portal_links"
    )
    relationship = models.CharField(max_length=20, choices=Relationship.choices)
    verified_at = models.DateTimeField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="portal_links_created",
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user", "patient"],
                condition=Q(revoked_at__isnull=True),
                name="portal_unique_active_user_patient",
            ),
        ]
        indexes = [models.Index(fields=["clinic", "user"])]


class DataRequestType(models.TextChoices):
    ACCESS = "access", "Access"
    CORRECTION = "correction", "Correction"
    ERASURE = "erasure", "Erasure"
    NOMINATION = "nomination", "Nomination"
    WITHDRAW_CONSENT = "withdraw_consent", "Withdraw consent"


class DataRequestStatus(models.TextChoices):
    OPEN = "open", "Open"
    IN_PROGRESS = "in_progress", "In progress"
    COMPLETED = "completed", "Completed"
    REJECTED = "rejected", "Rejected"


class DataRequest(ClinicOwnedModel):
    """DPDP-style data principal request tracker. Does not auto-delete clinical rows."""

    portal_user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="data_requests"
    )
    patient = models.ForeignKey(
        "patients.Patient", on_delete=models.PROTECT, related_name="data_requests"
    )
    request_type = models.CharField(max_length=32, choices=DataRequestType.choices)
    status = models.CharField(
        max_length=20, choices=DataRequestStatus.choices, default=DataRequestStatus.OPEN
    )
    detail = models.CharField(max_length=500, blank=True)
    decision_reason = models.CharField(max_length=500, blank=True)
    closed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["clinic", "id"], name="portal_datareq_clinic_id_uniq"),
        ]


class ConsentRecord(ClinicOwnedModel):
    patient = models.ForeignKey(
        "patients.Patient", on_delete=models.PROTECT, related_name="consent_records"
    )
    purpose = models.CharField(max_length=100)
    version = models.CharField(max_length=20, default="1")
    granted_at = models.DateTimeField()
    withdrawn_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["clinic", "id"], name="portal_consent_clinic_id_uniq"),
        ]


class PortalVerificationChallenge(TimeStampedModel):
    """OTP challenge. Responses must not reveal whether a patient exists."""

    clinic = models.ForeignKey("clinics.Clinic", on_delete=models.PROTECT)
    patient = models.ForeignKey(
        "patients.Patient", on_delete=models.PROTECT, null=True, blank=True
    )
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    channel = models.CharField(max_length=20, default="sms")
    code_hash = models.CharField(max_length=128)
    expires_at = models.DateTimeField()
    consumed_at = models.DateTimeField(null=True, blank=True)
    attempts = models.PositiveSmallIntegerField(default=0)
