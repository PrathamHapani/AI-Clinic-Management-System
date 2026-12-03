from django.conf import settings
from django.db import models

from apps.core.models import ClinicOwnedModel, TimeStampedModel


class EncounterStatus(models.TextChoices):
    DRAFT = "draft", "Draft"
    SIGNED = "signed", "Signed"


class Encounter(ClinicOwnedModel):
    patient = models.ForeignKey(
        "patients.Patient", on_delete=models.PROTECT, related_name="encounters"
    )
    doctor = models.ForeignKey(
        "doctors.DoctorProfile", on_delete=models.PROTECT, related_name="encounters"
    )
    appointment = models.OneToOneField(
        "appointments.Appointment",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="encounter",
    )
    chief_complaint = models.TextField(blank=True)
    examination = models.TextField(blank=True)
    assessment = models.TextField(blank=True)
    plan = models.TextField(blank=True)
    status = models.CharField(
        max_length=20, choices=EncounterStatus.choices, default=EncounterStatus.DRAFT
    )
    signed_at = models.DateTimeField(null=True, blank=True)
    signed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="signed_encounters",
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["clinic", "id"], name="mr_encounter_clinic_id_uniq"
            ),
        ]
        indexes = [
            models.Index(fields=["clinic", "patient", "created_at"]),
        ]
        ordering = ["-created_at"]


class EncounterAddendum(TimeStampedModel):
    clinic = models.ForeignKey(
        "clinics.Clinic", on_delete=models.PROTECT, related_name="encounter_addenda"
    )
    encounter = models.ForeignKey(
        Encounter, on_delete=models.PROTECT, related_name="addenda"
    )
    text = models.TextField()
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="encounter_addenda",
    )

    class Meta:
        ordering = ["created_at"]
        verbose_name_plural = "encounter addenda"


class VitalSign(ClinicOwnedModel):
    encounter = models.ForeignKey(
        Encounter, on_delete=models.PROTECT, related_name="vitals"
    )
    height_cm = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)
    weight_kg = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)
    systolic_bp = models.PositiveSmallIntegerField(null=True, blank=True)
    diastolic_bp = models.PositiveSmallIntegerField(null=True, blank=True)
    pulse = models.PositiveSmallIntegerField(null=True, blank=True)
    temperature_c = models.DecimalField(
        max_digits=4, decimal_places=1, null=True, blank=True
    )
    spo2 = models.PositiveSmallIntegerField(null=True, blank=True)
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["clinic", "id"], name="mr_vitalsign_clinic_id_uniq"
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(height_cm__isnull=True)
                    | (models.Q(height_cm__gte=30) & models.Q(height_cm__lte=250))
                ),
                name="mr_vitals_height_range",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(weight_kg__isnull=True)
                    | (models.Q(weight_kg__gte=1) & models.Q(weight_kg__lte=400))
                ),
                name="mr_vitals_weight_range",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(systolic_bp__isnull=True)
                    | (models.Q(systolic_bp__gte=50) & models.Q(systolic_bp__lte=300))
                ),
                name="mr_vitals_sys_range",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(diastolic_bp__isnull=True)
                    | (models.Q(diastolic_bp__gte=20) & models.Q(diastolic_bp__lte=200))
                ),
                name="mr_vitals_dia_range",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(pulse__isnull=True)
                    | (models.Q(pulse__gte=20) & models.Q(pulse__lte=300))
                ),
                name="mr_vitals_pulse_range",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(temperature_c__isnull=True)
                    | (models.Q(temperature_c__gte=30) & models.Q(temperature_c__lte=45))
                ),
                name="mr_vitals_temp_range",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(spo2__isnull=True)
                    | (models.Q(spo2__gte=50) & models.Q(spo2__lte=100))
                ),
                name="mr_vitals_spo2_range",
            ),
        ]


class DiagnosisType(models.TextChoices):
    PRIMARY = "primary", "Primary"
    SECONDARY = "secondary", "Secondary"


class Diagnosis(ClinicOwnedModel):
    encounter = models.ForeignKey(
        Encounter, on_delete=models.PROTECT, related_name="diagnoses"
    )
    code = models.CharField(max_length=32, blank=True)
    text = models.CharField(max_length=255)
    diagnosis_type = models.CharField(
        max_length=20, choices=DiagnosisType.choices, default=DiagnosisType.PRIMARY
    )

    class Meta:
        verbose_name_plural = "diagnoses"
        constraints = [
            models.UniqueConstraint(
                fields=["clinic", "id"], name="mr_diagnosis_clinic_id_uniq"
            ),
        ]


class PatientAllergy(ClinicOwnedModel):
    patient = models.ForeignKey(
        "patients.Patient", on_delete=models.PROTECT, related_name="allergies"
    )
    substance = models.CharField(max_length=150)
    reaction = models.CharField(max_length=255, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        verbose_name_plural = "patient allergies"
        constraints = [
            models.UniqueConstraint(
                fields=["clinic", "id"], name="mr_allergy_clinic_id_uniq"
            ),
        ]


class PatientCondition(ClinicOwnedModel):
    patient = models.ForeignKey(
        "patients.Patient", on_delete=models.PROTECT, related_name="conditions"
    )
    name = models.CharField(max_length=150)
    noted_on = models.DateField(null=True, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["clinic", "id"], name="mr_condition_clinic_id_uniq"
            ),
        ]
