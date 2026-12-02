from django.conf import settings
from django.core.validators import RegexValidator
from django.db import models

from apps.core.models import ClinicOwnedModel, TimeStampedModel


class Role(models.TextChoices):
    CLINIC_ADMIN = "clinic_admin", "Clinic Admin"
    DOCTOR = "doctor", "Doctor"
    RECEPTIONIST = "receptionist", "Receptionist"
    NURSE = "nurse", "Nurse"
    PHARMACIST = "pharmacist", "Pharmacist"
    LAB_TECH = "lab_tech", "Laboratory Technician"
    ACCOUNTANT = "accountant", "Accountant"


class Clinic(TimeStampedModel):
    name = models.CharField(max_length=200)
    code = models.CharField(
        max_length=20,
        unique=True,
        validators=[RegexValidator(r"^[A-Z0-9]{2,20}$", "Use 2-20 capital letters or digits.")],
    )
    timezone = models.CharField(max_length=50, default="Asia/Kolkata")
    gstin = models.CharField(max_length=15, blank=True)
    ai_enabled = models.BooleanField(default=False)  # AI stays off until a clinic admin opts in
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.name} ({self.code})"


class ClinicMembership(TimeStampedModel):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="memberships"
    )
    clinic = models.ForeignKey(Clinic, on_delete=models.PROTECT, related_name="memberships")
    role = models.CharField(max_length=20, choices=Role.choices)
    is_active = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user", "clinic", "role"], name="unique_user_clinic_role"
            ),
        ]
        indexes = [models.Index(fields=["clinic", "role"])]

    def __str__(self):
        return f"{self.user} - {self.role} @ {self.clinic.code}"


class NumberSequence(ClinicOwnedModel):
    """
    Per-clinic counters (invoice no., MRN, etc.).
    Issue numbers via services.next_number() which locks the row.
    """

    kind = models.CharField(max_length=40)
    period = models.CharField(max_length=20, blank=True, default="")
    last_value = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["clinic", "kind", "period"],
                name="clinics_numbersequence_unique",
            ),
            models.UniqueConstraint(
                fields=["clinic", "id"],
                name="clinics_numbersequence_clinic_id_uniq",
            ),
        ]

    def __str__(self):
        return f"{self.clinic.code}:{self.kind}:{self.period or '-'}={self.last_value}"
