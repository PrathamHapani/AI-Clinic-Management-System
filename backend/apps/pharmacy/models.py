from django.db import models

from apps.core.models import ClinicOwnedModel


class Dispense(ClinicOwnedModel):
    patient = models.ForeignKey(
        "patients.Patient", on_delete=models.PROTECT, null=True, blank=True, related_name="dispenses"
    )
    notes = models.CharField(max_length=255, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["clinic", "id"], name="pharmacy_dispense_clinic_id_uniq"),
        ]


class DispenseItem(ClinicOwnedModel):
    dispense = models.ForeignKey(Dispense, on_delete=models.PROTECT, related_name="items")
    prescription_item = models.ForeignKey(
        "prescriptions.PrescriptionItem",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="dispense_items",
    )
    batch = models.ForeignKey("inventory.StockBatch", on_delete=models.PROTECT, related_name="dispense_items")
    quantity = models.DecimalField(max_digits=12, decimal_places=2)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["clinic", "id"], name="pharmacy_dispenseitem_clinic_id_uniq"),
        ]
