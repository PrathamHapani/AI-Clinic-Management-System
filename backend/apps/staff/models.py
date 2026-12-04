from django.conf import settings
from django.contrib.postgres.constraints import ExclusionConstraint
from django.contrib.postgres.fields import DateTimeRangeField, RangeOperators
from django.db import models
from django.db.models import Func, Q, Value

from apps.core.models import ClinicOwnedModel


class TsTzRange(Func):
    function = "TSTZRANGE"
    output_field = DateTimeRangeField()


class StaffProfile(ClinicOwnedModel):
    """Clinic staff row linked to a user membership."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="staff_profiles",
    )
    employee_code = models.CharField(max_length=32, blank=True)
    designation = models.CharField(max_length=100, blank=True)
    job_title = models.CharField(
        max_length=100,
        blank=True,
        help_text="Legacy label; prefer designation going forward.",
    )
    joined_on = models.DateField(null=True, blank=True)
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
            models.UniqueConstraint(
                fields=["clinic", "employee_code"],
                name="staff_profile_unique_employee_code",
                condition=~Q(employee_code=""),
            ),
        ]

    def __str__(self):
        return f"{self.user} @ {self.clinic.code}"


class ShiftStatus(models.TextChoices):
    SCHEDULED = "scheduled", "Scheduled"
    COMPLETED = "completed", "Completed"
    CANCELLED = "cancelled", "Cancelled"


class Shift(ClinicOwnedModel):
    staff = models.ForeignKey(StaffProfile, on_delete=models.PROTECT, related_name="shifts")
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    status = models.CharField(
        max_length=20,
        choices=ShiftStatus.choices,
        default=ShiftStatus.SCHEDULED,
        db_index=True,
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["clinic", "id"], name="staff_shift_clinic_id_uniq"),
            models.CheckConstraint(
                condition=Q(ends_at__gt=models.F("starts_at")),
                name="staff_shift_ends_after_starts",
            ),
            ExclusionConstraint(
                name="staff_no_shift_overlap",
                expressions=[
                    ("staff", RangeOperators.EQUAL),
                    (TsTzRange("starts_at", "ends_at", Value("[)")), RangeOperators.OVERLAPS),
                ],
                condition=Q(status=ShiftStatus.SCHEDULED),
            ),
        ]
        indexes = [
            models.Index(fields=["clinic", "staff", "starts_at"]),
            models.Index(fields=["clinic", "status", "starts_at"]),
        ]
        ordering = ["starts_at"]


class Attendance(ClinicOwnedModel):
    staff = models.ForeignKey(
        StaffProfile, on_delete=models.PROTECT, related_name="attendance_records"
    )
    check_in = models.DateTimeField()
    check_out = models.DateTimeField(null=True, blank=True)
    source = models.CharField(max_length=40, default="manual")

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["clinic", "id"], name="staff_attendance_clinic_id_uniq"
            ),
            models.CheckConstraint(
                condition=Q(check_out__isnull=True) | Q(check_out__gt=models.F("check_in")),
                name="staff_attendance_checkout_after_checkin",
            ),
            models.UniqueConstraint(
                fields=["clinic", "staff"],
                condition=Q(check_out__isnull=True),
                name="staff_one_open_attendance",
            ),
        ]
        indexes = [models.Index(fields=["clinic", "staff", "check_in"])]
        ordering = ["-check_in"]


class LeaveType(models.TextChoices):
    CASUAL = "casual", "Casual"
    SICK = "sick", "Sick"
    EARNED = "earned", "Earned"
    UNPAID = "unpaid", "Unpaid"
    OTHER = "other", "Other"


class LeaveStatus(models.TextChoices):
    PENDING = "pending", "Pending"
    APPROVED = "approved", "Approved"
    REJECTED = "rejected", "Rejected"
    CANCELLED = "cancelled", "Cancelled"


class LeaveRequest(ClinicOwnedModel):
    staff = models.ForeignKey(
        StaffProfile, on_delete=models.PROTECT, related_name="leave_requests"
    )
    leave_type = models.CharField(max_length=20, choices=LeaveType.choices)
    starts_on = models.DateField()
    ends_on = models.DateField()
    reason = models.CharField(max_length=500, blank=True)
    status = models.CharField(
        max_length=20,
        choices=LeaveStatus.choices,
        default=LeaveStatus.PENDING,
        db_index=True,
    )
    decided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="leave_decisions",
    )
    decided_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["clinic", "id"], name="staff_leave_clinic_id_uniq"),
            models.CheckConstraint(
                condition=Q(ends_on__gte=models.F("starts_on")),
                name="staff_leave_ends_on_or_after_starts",
            ),
        ]
        indexes = [
            models.Index(fields=["clinic", "staff", "starts_on"]),
            models.Index(fields=["clinic", "status", "starts_on"]),
        ]
        ordering = ["-starts_on"]
