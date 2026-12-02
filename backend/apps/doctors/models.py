from django.conf import settings
from django.db import models

from apps.core.models import ClinicOwnedModel


class DoctorProfile(ClinicOwnedModel):
    """Minimal doctor row — scheduling phases expand this."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="doctor_profiles",
    )
    specialty = models.CharField(max_length=100, blank=True)
    registration_no = models.CharField(max_length=64, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["clinic", "user"],
                name="doctor_profile_unique_clinic_user",
            ),
            models.UniqueConstraint(
                fields=["clinic", "id"],
                name="doctor_profile_clinic_id_uniq",
            ),
        ]

    def __str__(self):
        return f"Dr {self.user} @ {self.clinic.code}"
