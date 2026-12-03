from django.db import models

from apps.core.models import ClinicOwnedModel


class PrescriptionStatus(models.TextChoices):
    DRAFT = "draft", "Draft"
    ISSUED = "issued", "Issued"
    SUPERSEDED = "superseded", "Superseded"
    CANCELLED = "cancelled", "Cancelled"


class Prescription(ClinicOwnedModel):
    encounter = models.ForeignKey(
        "medical_records.Encounter",
        on_delete=models.PROTECT,
        related_name="prescriptions",
    )
    patient = models.ForeignKey(
        "patients.Patient", on_delete=models.PROTECT, related_name="prescriptions"
    )
    doctor = models.ForeignKey(
        "doctors.DoctorProfile", on_delete=models.PROTECT, related_name="prescriptions"
    )
    number = models.CharField(max_length=32)
    status = models.CharField(
        max_length=20, choices=PrescriptionStatus.choices, default=PrescriptionStatus.DRAFT
    )
    issued_at = models.DateTimeField(null=True, blank=True)
    supersedes = models.ForeignKey(
        "self",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="superseded_by_set",
    )
    notes = models.CharField(max_length=500, blank=True)
    allergy_ack = models.BooleanField(default=False)
    allergy_warnings = models.JSONField(default=list, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["clinic", "number"], name="rx_unique_clinic_number"
            ),
            models.UniqueConstraint(
                fields=["clinic", "id"], name="rx_prescription_clinic_id_uniq"
            ),
        ]


class PrescriptionItem(ClinicOwnedModel):
    prescription = models.ForeignKey(
        Prescription, on_delete=models.PROTECT, related_name="items"
    )
    drug_name = models.CharField(max_length=200)
    # inventory_item link added in Phase 14
    dose = models.CharField(max_length=100)
    frequency = models.CharField(max_length=100)
    route = models.CharField(max_length=50, blank=True)
    days = models.PositiveSmallIntegerField(default=1)
    quantity = models.DecimalField(max_digits=10, decimal_places=2, default=1)
    instructions = models.CharField(max_length=255, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["clinic", "id"], name="rx_item_clinic_id_uniq"
            ),
        ]
