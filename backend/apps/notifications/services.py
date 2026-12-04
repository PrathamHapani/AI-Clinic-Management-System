from __future__ import annotations

import logging
from datetime import timedelta, timezone as dt_timezone

from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.core.db import set_clinic_context
from apps.notifications.models import (
    ChannelPreference,
    DeliveryAttempt,
    Notification,
    NotificationStatus,
)
from apps.notifications.providers import get_provider

logger = logging.getLogger("apps.notifications")

MAX_ATTEMPTS = 5


def send_console_notification(*, channel: str, recipient: str, subject: str, body: str) -> None:
    """Backward-compatible helper used by 2FA / portal OTP."""
    provider = get_provider()
    provider.send(channel=channel, recipient=recipient, subject=subject, body=body)
    message = f"[notify:{channel}] to={recipient} subject={subject} body={body}"
    logger.info(message)


def is_opted_out(*, clinic, patient, channel: str) -> bool:
    pref = ChannelPreference.objects.filter(
        clinic=clinic, patient=patient, channel=channel
    ).first()
    return bool(pref and pref.opted_out_at and (pref.opted_in_at is None or pref.opted_out_at >= pref.opted_in_at))


def in_quiet_hours(*, clinic, when=None) -> bool:
    """Quiet hours 21:00–08:00 clinic local time."""
    from zoneinfo import ZoneInfo

    when = when or timezone.now()
    local = when.astimezone(ZoneInfo(clinic.timezone or "Asia/Kolkata"))
    return local.hour >= 21 or local.hour < 8


@transaction.atomic
def enqueue_notification(
    *,
    clinic,
    channel: str,
    subject: str,
    body: str,
    dedupe_key: str,
    recipient_user=None,
    recipient_patient=None,
    scheduled_at=None,
    context=None,
) -> Notification | None:
    set_clinic_context(clinic.id)
    if recipient_patient and is_opted_out(
        clinic=clinic, patient=recipient_patient, channel=channel
    ):
        return None
    when = scheduled_at or timezone.now()
    if in_quiet_hours(clinic=clinic, when=when) and channel in {"sms", "whatsapp"}:
        # push to next 08:00 local
        from zoneinfo import ZoneInfo
        from datetime import datetime, time

        tz = ZoneInfo(clinic.timezone or "Asia/Kolkata")
        local = when.astimezone(tz)
        next_morning = datetime.combine(local.date() + timedelta(days=1), time(8, 0), tzinfo=tz)
        if local.hour < 8:
            next_morning = datetime.combine(local.date(), time(8, 0), tzinfo=tz)
        when = next_morning.astimezone(dt_timezone.utc)
    try:
        with transaction.atomic():
            note = Notification.objects.create(
                clinic=clinic,
                channel=channel,
                subject=subject,
                body=body,
                dedupe_key=dedupe_key,
                recipient_user=recipient_user,
                recipient_patient=recipient_patient,
                scheduled_at=when,
                context=context or {},
                status=NotificationStatus.QUEUED,
            )
    except IntegrityError:
        return Notification.objects.filter(clinic=clinic, dedupe_key=dedupe_key).first()
    return note


@transaction.atomic
def deliver_notification(*, notification_id) -> Notification:
    note = Notification.objects.select_for_update().get(id=notification_id)
    if note.status in {NotificationStatus.SENT, NotificationStatus.CANCELLED, NotificationStatus.DEAD}:
        return note
    set_clinic_context(note.clinic_id)
    note.status = NotificationStatus.SENDING
    note.attempt_count += 1
    note.save(update_fields=["status", "attempt_count", "updated_at"])
    recipient = ""
    if note.recipient_patient_id:
        patient = note.recipient_patient
        recipient = patient.phone or patient.email or str(patient.id)
    elif note.recipient_user_id:
        recipient = note.recipient_user.email
    provider = get_provider()
    result = provider.send(
        channel=note.channel, recipient=recipient, subject=note.subject, body=note.body
    )
    DeliveryAttempt.objects.create(
        notification=note,
        clinic=note.clinic,
        provider=provider.name,
        status="sent" if result.ok else "failed",
        response_code=result.response_code,
        detail=result.detail[:255],
    )
    if result.ok:
        note.status = NotificationStatus.SENT
    elif note.attempt_count >= MAX_ATTEMPTS:
        note.status = NotificationStatus.DEAD
    else:
        note.status = NotificationStatus.FAILED
    note.save(update_fields=["status", "updated_at"])
    return note


def queue_appointment_reminder(*, appointment_id: str, clinic_id: str, patient_ref: str) -> None:
    """
    Called via transaction.on_commit after booking.
    Celery task in production; eager/synchronous here.
    """
    from apps.clinics.models import Clinic
    from apps.patients.models import Patient

    clinic = Clinic.objects.filter(id=clinic_id).first()
    if clinic is None:
        return
    patient = Patient.objects.filter(clinic=clinic, id=patient_ref).first()
    note = enqueue_notification(
        clinic=clinic,
        channel="sms",
        subject="appointment_reminder",
        body="Your appointment reminder is ready. Log in to view details.",
        dedupe_key=f"appt-reminder:{appointment_id}",
        recipient_patient=patient,
        context={"appointment_id": appointment_id},
    )
    if note and note.status == NotificationStatus.QUEUED:
        # Eager delivery for tests/dev
        from django.conf import settings

        if getattr(settings, "CELERY_TASK_ALWAYS_EAGER", True):
            deliver_notification(notification_id=note.id)


def cancel_appointment_reminder(*, appointment_id: str, clinic) -> None:
    set_clinic_context(clinic.id)
    Notification.objects.filter(
        clinic=clinic,
        dedupe_key=f"appt-reminder:{appointment_id}",
        status=NotificationStatus.QUEUED,
    ).update(status=NotificationStatus.CANCELLED)


def verify_webhook_signature(*, secret: str, payload: bytes, signature: str) -> bool:
    import hashlib
    import hmac

    expected = hmac.new(secret.encode(), payload, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature or "")
