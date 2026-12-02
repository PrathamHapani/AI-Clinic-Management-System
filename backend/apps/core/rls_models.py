"""Concrete clinic-owned tables used to prove RLS + composite FK isolation."""

from django.db import models

from apps.core.models import ClinicOwnedModel


class ClinicIsolationProbe(ClinicOwnedModel):
    label = models.CharField(max_length=100)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["clinic", "id"],
                name="core_probe_clinic_id_uniq",
            ),
        ]

    def __str__(self):
        return self.label


class ClinicIsolationProbeItem(ClinicOwnedModel):
    """
    Child row must reference a parent in the SAME clinic.
    Composite FK is added in a SQL migration (Django has no native composite FK).
    """

    probe = models.ForeignKey(
        ClinicIsolationProbe,
        on_delete=models.PROTECT,
        related_name="items",
    )
    note = models.CharField(max_length=100)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["clinic", "id"],
                name="core_probeitem_clinic_id_uniq",
            ),
        ]
