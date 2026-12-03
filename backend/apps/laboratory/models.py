from django.conf import settings
from django.db import models

from apps.core.models import ClinicOwnedModel


class LabTest(ClinicOwnedModel):
    code = models.CharField(max_length=32)
    name = models.CharField(max_length=150)
    price = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    sample_type = models.CharField(max_length=50, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["clinic", "code"], name="lab_test_unique_code"),
            models.UniqueConstraint(fields=["clinic", "id"], name="lab_test_clinic_id_uniq"),
        ]


class LabTestParameter(ClinicOwnedModel):
    test = models.ForeignKey(LabTest, on_delete=models.PROTECT, related_name="parameters")
    name = models.CharField(max_length=100)
    unit = models.CharField(max_length=40, blank=True)
    ref_low = models.DecimalField(max_digits=12, decimal_places=3, null=True, blank=True)
    ref_high = models.DecimalField(max_digits=12, decimal_places=3, null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["clinic", "id"], name="lab_param_clinic_id_uniq"),
        ]


class LabOrderStatus(models.TextChoices):
    ORDERED = "ordered", "Ordered"
    SAMPLE_COLLECTED = "sample_collected", "Sample collected"
    RESULTED = "resulted", "Resulted"
    VERIFIED = "verified", "Verified"
    CANCELLED = "cancelled", "Cancelled"


class LabOrder(ClinicOwnedModel):
    patient = models.ForeignKey("patients.Patient", on_delete=models.PROTECT, related_name="lab_orders")
    doctor = models.ForeignKey("doctors.DoctorProfile", on_delete=models.PROTECT, related_name="lab_orders")
    encounter = models.ForeignKey(
        "medical_records.Encounter",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="lab_orders",
    )
    status = models.CharField(
        max_length=20, choices=LabOrderStatus.choices, default=LabOrderStatus.ORDERED
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["clinic", "id"], name="lab_order_clinic_id_uniq"),
        ]


class LabOrderItem(ClinicOwnedModel):
    order = models.ForeignKey(LabOrder, on_delete=models.PROTECT, related_name="items")
    test = models.ForeignKey(LabTest, on_delete=models.PROTECT, related_name="order_items")
    status = models.CharField(
        max_length=20, choices=LabOrderStatus.choices, default=LabOrderStatus.ORDERED
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["clinic", "id"], name="lab_orderitem_clinic_id_uniq"),
        ]


class ResultFlag(models.TextChoices):
    NORMAL = "normal", "Normal"
    LOW = "low", "Low"
    HIGH = "high", "High"
    CRITICAL = "critical", "Critical"


class LabResult(ClinicOwnedModel):
    order_item = models.ForeignKey(LabOrderItem, on_delete=models.PROTECT, related_name="results")
    parameter = models.ForeignKey(LabTestParameter, on_delete=models.PROTECT, related_name="results")
    value = models.DecimalField(max_digits=14, decimal_places=3)
    flag = models.CharField(max_length=20, choices=ResultFlag.choices)
    entered_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="lab_results_entered"
    )
    verified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="lab_results_verified",
    )
    verified_at = models.DateTimeField(null=True, blank=True)
    version = models.PositiveSmallIntegerField(default=1)
    correction_reason = models.CharField(max_length=255, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["clinic", "order_item", "parameter", "version"],
                name="lab_result_unique_version",
            ),
            models.UniqueConstraint(fields=["clinic", "id"], name="lab_result_clinic_id_uniq"),
        ]
