from django.db import models

from apps.core.models import ClinicOwnedModel


class Document(ClinicOwnedModel):
    class Kind(models.TextChoices):
        LAB_REPORT = "lab_report", "Lab report"
        PRESCRIPTION_PDF = "prescription_pdf", "Prescription PDF"
        INVOICE_PDF = "invoice_pdf", "Invoice PDF"
        OTHER = "other", "Other"

    class ScanStatus(models.TextChoices):
        PENDING = "pending", "Pending"
        CLEAN = "clean", "Clean"
        REJECTED = "rejected", "Rejected"

    patient = models.ForeignKey(
        "patients.Patient",
        on_delete=models.PROTECT,
        related_name="documents",
    )
    encounter = models.ForeignKey(
        "medical_records.Encounter",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="documents",
    )
    kind = models.CharField(max_length=32, choices=Kind.choices, default=Kind.OTHER)
    storage_key = models.CharField(max_length=255, unique=True)
    original_name = models.CharField(max_length=255, blank=True)
    mime = models.CharField(max_length=100)
    size = models.PositiveIntegerField()
    sha256 = models.CharField(max_length=64)
    scan_status = models.CharField(
        max_length=20, choices=ScanStatus.choices, default=ScanStatus.PENDING
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["clinic", "id"], name="files_document_clinic_id_uniq"
            ),
        ]
        indexes = [models.Index(fields=["clinic", "patient"])]
