from django.conf import settings
from django.db import models

from apps.core.models import ClinicOwnedModel


class StaffProfile(ClinicOwnedModel):
    """Minimal staff row — appointments and roster phases expand this."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="staff_profiles",
    )
    job_title = models.CharField(max_length=100, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["clinic", "user"],
                name="staff_profile_unique_clinic_user",
            ),
            models.UniqueConstraint(
                fields=["clinic", "id"],
                name="staff_profile_clinic_id_uniq",
            ),
        ]

    def __str__(self):
        return f"{self.user} @ {self.clinic.code}"
