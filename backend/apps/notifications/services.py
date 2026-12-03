from __future__ import annotations

import logging

logger = logging.getLogger("apps.notifications")


def send_console_notification(*, channel: str, recipient: str, subject: str, body: str) -> None:
    """
    Phase 6 stub. Real SMS/email arrives in Phase 18.
    Never log secrets (TOTP codes, passwords, recovery codes).
    """
    message = f"[notify:{channel}] to={recipient} subject={subject} body={body}"
    logger.info(message)
    print(message)


def queue_appointment_reminder(*, appointment_id: str, clinic_id: str, patient_ref: str) -> None:
    """
    Stub queued after booking commits. Celery replaces this in Phase 18.
    Does not send PHI — only opaque ids.
    """
    send_console_notification(
        channel="reminder_queue",
        recipient=patient_ref,
        subject="appointment_reminder_queued",
        body=f"appointment_id={appointment_id} clinic_id={clinic_id}",
    )
