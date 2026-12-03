from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models

from apps.core.models import ClinicOwnedModel


class DoctorProfile(ClinicOwnedModel):
    """Minimal doctor row — scheduling phases expand this."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="doctor_profiles",
    )
    specialty = models.CharField(max_length=100, blank=True)
    registration_no = models.CharField(max_length=64, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["clinic", "user"],
                name="doctor_profile_unique_clinic_user",
            ),
            models.UniqueConstraint(
                fields=["clinic", "id"],
                name="doctor_profile_clinic_id_uniq",
            ),
        ]

    def __str__(self):
        return f"Dr {self.user} @ {self.clinic.code}"


class DoctorAvailability(ClinicOwnedModel):
    """Weekly recurring availability window for a doctor."""

    doctor = models.ForeignKey(
        DoctorProfile,
        on_delete=models.PROTECT,
        related_name="availabilities",
    )
    weekday = models.PositiveSmallIntegerField(
        help_text="0=Monday … 6=Sunday (Python datetime.weekday())"
    )
    start_time = models.TimeField()
    end_time = models.TimeField()
    slot_minutes = models.PositiveSmallIntegerField(default=15)
    is_active = models.BooleanField(default=True)

    class Meta:
        verbose_name_plural = "doctor availabilities"
        constraints = [
            models.UniqueConstraint(
                fields=["clinic", "id"],
                name="doctors_availability_clinic_id_uniq",
            ),
            models.CheckConstraint(
                condition=models.Q(weekday__gte=0) & models.Q(weekday__lte=6),
                name="doctors_availability_weekday_range",
            ),
            models.CheckConstraint(
                condition=models.Q(end_time__gt=models.F("start_time")),
                name="doctors_availability_no_inverted_range",
            ),
            models.CheckConstraint(
                condition=models.Q(slot_minutes__gte=5) & models.Q(slot_minutes__lte=240),
                name="doctors_availability_slot_minutes_range",
            ),
        ]
        indexes = [models.Index(fields=["clinic", "doctor", "weekday"])]

    def clean(self):
        super().clean()
        if self.end_time <= self.start_time:
            raise ValidationError({"end_time": "End must be after start."})

    def __str__(self):
        return f"{self.doctor_id} wd={self.weekday} {self.start_time}-{self.end_time}"


class DoctorAvailabilityException(ClinicOwnedModel):
    """One-off leave / holiday / blocked window for a doctor."""

    class Reason(models.TextChoices):
        LEAVE = "leave", "Leave"
        HOLIDAY = "holiday", "Holiday"
        BLOCKED = "blocked", "Blocked"

    doctor = models.ForeignKey(
        DoctorProfile,
        on_delete=models.PROTECT,
        related_name="availability_exceptions",
    )
    date = models.DateField()
    start_time = models.TimeField(null=True, blank=True)
    end_time = models.TimeField(null=True, blank=True)
    reason = models.CharField(max_length=20, choices=Reason.choices)
    note = models.CharField(max_length=255, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["clinic", "id"],
                name="doctors_avail_exception_clinic_id_uniq",
            ),
        ]
        indexes = [models.Index(fields=["clinic", "doctor", "date"])]

    def clean(self):
        super().clean()
        if (self.start_time is None) ^ (self.end_time is None):
            raise ValidationError("Provide both start and end, or neither (full day).")
        if self.start_time and self.end_time and self.end_time <= self.start_time:
            raise ValidationError({"end_time": "End must be after start."})

    def __str__(self):
        return f"{self.doctor_id} {self.date} {self.reason}"
