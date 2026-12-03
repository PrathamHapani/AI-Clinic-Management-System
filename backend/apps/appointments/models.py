from django.conf import settings
from django.contrib.postgres.constraints import ExclusionConstraint
from django.contrib.postgres.fields import DateTimeRangeField, RangeOperators
from django.db import models
from django.db.models import Func, Q, Value

from apps.core.models import ClinicOwnedModel, TimeStampedModel


class TsTzRange(Func):
    function = "TSTZRANGE"
    output_field = DateTimeRangeField()


class AppointmentStatus(models.TextChoices):
    SCHEDULED = "scheduled", "Scheduled"
    CHECKED_IN = "checked_in", "Checked in"
    IN_CONSULTATION = "in_consultation", "In consultation"
    COMPLETED = "completed", "Completed"
    CANCELLED = "cancelled", "Cancelled"
    NO_SHOW = "no_show", "No show"


# Statuses that still occupy the doctor's calendar slot
ACTIVE_SLOT_STATUSES = frozenset(
    {
        AppointmentStatus.SCHEDULED,
        AppointmentStatus.CHECKED_IN,
        AppointmentStatus.IN_CONSULTATION,
    }
)


class Appointment(ClinicOwnedModel):
    patient = models.ForeignKey(
        "patients.Patient",
        on_delete=models.PROTECT,
        related_name="appointments",
    )
    doctor = models.ForeignKey(
        "doctors.DoctorProfile",
        on_delete=models.PROTECT,
        related_name="appointments",
    )
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    status = models.CharField(
        max_length=20,
        choices=AppointmentStatus.choices,
        default=AppointmentStatus.SCHEDULED,
        db_index=True,
    )
    token_no = models.PositiveIntegerField(null=True, blank=True)
    is_overbook = models.BooleanField(default=False)
    reason = models.CharField(max_length=255, blank=True)
    notes = models.CharField(max_length=500, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["clinic", "id"],
                name="appointments_appointment_clinic_id_uniq",
            ),
            models.CheckConstraint(
                condition=models.Q(ends_at__gt=models.F("starts_at")),
                name="appointments_ends_after_starts",
            ),
            models.UniqueConstraint(
                fields=["clinic", "doctor", "starts_at", "token_no"],
                name="appointments_token_unique_per_doctor_start_day_proxy",
                condition=models.Q(token_no__isnull=False),
            ),
            ExclusionConstraint(
                name="appointments_no_doctor_overlap",
                expressions=[
                    ("doctor", RangeOperators.EQUAL),
                    (
                        TsTzRange("starts_at", "ends_at", Value("[)")),
                        RangeOperators.OVERLAPS,
                    ),
                ],
                condition=Q(is_overbook=False)
                & Q(
                    status__in=[
                        AppointmentStatus.SCHEDULED,
                        AppointmentStatus.CHECKED_IN,
                        AppointmentStatus.IN_CONSULTATION,
                    ]
                ),
            ),
        ]
        indexes = [
            models.Index(fields=["clinic", "doctor", "starts_at"]),
            models.Index(fields=["clinic", "patient", "starts_at"]),
            models.Index(fields=["clinic", "status", "starts_at"]),
        ]
        ordering = ["starts_at"]

    def __str__(self):
        return f"{self.starts_at} {self.status} doc={self.doctor_id}"


class AppointmentStatusHistory(TimeStampedModel):
    """Append-only status change log (not clinic-owned abstract — still has clinic FK)."""

    clinic = models.ForeignKey(
        "clinics.Clinic",
        on_delete=models.PROTECT,
        related_name="appointment_status_history",
    )
    appointment = models.ForeignKey(
        Appointment,
        on_delete=models.PROTECT,
        related_name="status_history",
    )
    from_status = models.CharField(max_length=20, blank=True)
    to_status = models.CharField(max_length=20)
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="appointment_status_changes",
    )
    note = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["clinic", "appointment", "created_at"])]
        verbose_name_plural = "appointment status histories"

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise RuntimeError("AppointmentStatusHistory is append-only.")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise RuntimeError("AppointmentStatusHistory is append-only.")

    def __str__(self):
        return f"{self.appointment_id}: {self.from_status}→{self.to_status}"


class DoctorDayToken(ClinicOwnedModel):
    """Row-locked counter: token numbers per doctor per calendar day (clinic TZ)."""

    doctor = models.ForeignKey(
        "doctors.DoctorProfile",
        on_delete=models.PROTECT,
        related_name="day_tokens",
    )
    day = models.DateField()
    last_token = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["clinic", "doctor", "day"],
                name="appointments_doctor_day_token_uniq",
            ),
            models.UniqueConstraint(
                fields=["clinic", "id"],
                name="appointments_doctordaytoken_clinic_id_uniq",
            ),
        ]
