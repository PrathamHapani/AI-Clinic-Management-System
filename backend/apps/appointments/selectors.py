from __future__ import annotations

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from django.db.models import QuerySet
from django.utils import timezone

from apps.appointments.models import ACTIVE_SLOT_STATUSES, Appointment
from apps.doctors.models import DoctorAvailability, DoctorAvailabilityException, DoctorProfile


def appointments_for_clinic(*, clinic) -> QuerySet[Appointment]:
    return Appointment.objects.filter(clinic=clinic).select_related(
        "patient", "doctor", "doctor__user"
    )


def get_appointment(*, clinic, appointment_id) -> Appointment | None:
    return appointments_for_clinic(clinic=clinic).filter(id=appointment_id).first()


def todays_queue(*, clinic, doctor_id=None, on_date: date | None = None) -> QuerySet[Appointment]:
    tz = ZoneInfo(clinic.timezone or "Asia/Kolkata")
    day = on_date or timezone.now().astimezone(tz).date()
    start = datetime.combine(day, datetime.min.time(), tzinfo=tz)
    end = start + timedelta(days=1)
    qs = appointments_for_clinic(clinic=clinic).filter(
        starts_at__gte=start, starts_at__lt=end
    ).exclude(status="cancelled")
    if doctor_id:
        qs = qs.filter(doctor_id=doctor_id)
    return qs.order_by("starts_at", "token_no")


def _exception_blocks(slot_start: datetime, slot_end: datetime, exceptions) -> bool:
    for exc in exceptions:
        if exc.start_time is None:
            return True
        day = slot_start.date()
        tz = slot_start.tzinfo
        block_start = datetime.combine(day, exc.start_time, tzinfo=tz)
        block_end = datetime.combine(day, exc.end_time, tzinfo=tz)
        if slot_start < block_end and slot_end > block_start:
            return True
    return False


def available_slots(*, clinic, doctor: DoctorProfile, on_date: date) -> list[dict]:
    """
    Generate free slots from weekly availability minus exceptions and bookings.
    Times are returned as ISO strings in the clinic timezone.
    """
    tz = ZoneInfo(clinic.timezone or "Asia/Kolkata")
    weekday = on_date.weekday()
    windows = list(
        DoctorAvailability.objects.filter(
            clinic=clinic, doctor=doctor, weekday=weekday, is_active=True
        )
    )
    exceptions = list(
        DoctorAvailabilityException.objects.filter(
            clinic=clinic, doctor=doctor, date=on_date
        )
    )
    day_start = datetime.combine(on_date, datetime.min.time(), tzinfo=tz)
    day_end = day_start + timedelta(days=1)
    booked = list(
        Appointment.objects.filter(
            clinic=clinic,
            doctor=doctor,
            starts_at__gte=day_start,
            starts_at__lt=day_end,
            status__in=ACTIVE_SLOT_STATUSES,
            is_overbook=False,
        ).values_list("starts_at", "ends_at")
    )

    slots = []
    for window in windows:
        cursor = datetime.combine(on_date, window.start_time, tzinfo=tz)
        end = datetime.combine(on_date, window.end_time, tzinfo=tz)
        step = timedelta(minutes=window.slot_minutes)
        while cursor + step <= end:
            slot_end = cursor + step
            if not _exception_blocks(cursor, slot_end, exceptions):
                overlap = any(cursor < b_end and slot_end > b_start for b_start, b_end in booked)
                if not overlap:
                    slots.append(
                        {
                            "starts_at": cursor.isoformat(),
                            "ends_at": slot_end.isoformat(),
                            "slot_minutes": window.slot_minutes,
                        }
                    )
            cursor = slot_end
    return slots
