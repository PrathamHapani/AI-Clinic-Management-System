from django.core.validators import RegexValidator
from django.db import models

from apps.core.models import ClinicOwnedModel


class Sex(models.TextChoices):
    FEMALE = "female", "Female"
    MALE = "male", "Male"
    OTHER = "other", "Other"
    UNKNOWN = "unknown", "Unknown / prefer not to say"


class Patient(ClinicOwnedModel):
    """
    Clinic-scoped outpatient identity record (not a full EHR note store).

    DPDP / clinical data note: keep fields minimal; do not put diagnoses or
    free-text clinical history here. Confirm retention and consent rules with
    a professional before production use.
    """

    mrn = models.CharField(max_length=32, db_index=True)
    full_name = models.CharField(max_length=150)
    date_of_birth = models.DateField(null=True, blank=True)
    sex = models.CharField(max_length=16, choices=Sex.choices, default=Sex.UNKNOWN)
    phone = models.CharField(
        max_length=16,
        blank=True,
        validators=[
            RegexValidator(
                r"^$|^\+?[0-9]{10,15}$",
                "Use 10–15 digits, optional leading +.",
            )
        ],
    )
    email = models.EmailField(blank=True)
    address_line = models.CharField(max_length=255, blank=True)
    city = models.CharField(max_length=100, blank=True)
    state = models.CharField(max_length=100, blank=True)
    pincode = models.CharField(max_length=10, blank=True)
    emergency_contact_name = models.CharField(max_length=150, blank=True)
    emergency_contact_phone = models.CharField(max_length=16, blank=True)
    blood_group = models.CharField(max_length=8, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["clinic", "mrn"],
                name="patients_unique_clinic_mrn",
            ),
            models.UniqueConstraint(
                fields=["clinic", "id"],
                name="patients_patient_clinic_id_uniq",
            ),
        ]
        indexes = [
            models.Index(fields=["clinic", "full_name"]),
            models.Index(fields=["clinic", "phone"]),
        ]
        ordering = ["full_name", "mrn"]

    def __str__(self):
        return f"{self.mrn} — {self.full_name}"
