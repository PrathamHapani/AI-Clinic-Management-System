from django.conf import settings
from django.db import models
from django.utils import timezone
from uuid6 import uuid7


class UUIDModel(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid7, editable=False)

    class Meta:
        abstract = True


class TimeStampedModel(UUIDModel):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class ClinicOwnedModel(TimeStampedModel):
    """
    Abstract base for every row that belongs to exactly one clinic.
    String FKs avoid import cycles with clinics/accounts.
    """

    clinic = models.ForeignKey(
        "clinics.Clinic",
        on_delete=models.PROTECT,
        related_name="%(class)s_set",
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="%(class)s_created",
    )

    class Meta:
        abstract = True


class EmergencyAccessGrant(TimeStampedModel):
    """
    Break-glass access for platform admins to patient data.
    Legal note: confirm DPDP / clinical policy with a professional before production use.
    """

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="emergency_grants",
    )
    clinic = models.ForeignKey(
        "clinics.Clinic",
        on_delete=models.CASCADE,
        related_name="emergency_grants",
    )
    reason = models.CharField(max_length=500)
    expires_at = models.DateTimeField()
    revoked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        indexes = [
            models.Index(fields=["user", "clinic", "expires_at"]),
        ]

    def is_active(self) -> bool:
        if self.revoked_at is not None:
            return False
        return self.expires_at > timezone.now()


# Import concrete RLS demo models so Django registers them with the core app.
from apps.core.rls_models import ClinicIsolationProbe, ClinicIsolationProbeItem  # noqa: E402,F401
