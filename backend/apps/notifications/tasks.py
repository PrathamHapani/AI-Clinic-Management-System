from __future__ import annotations

from celery import shared_task


@shared_task(bind=True, max_retries=5, default_retry_delay=30)
def send_notification_task(self, notification_id: str):
    from apps.notifications.models import NotificationStatus
    from apps.notifications.services import deliver_notification

    note = deliver_notification(notification_id=notification_id)
    if note.status == NotificationStatus.FAILED:
        raise self.retry(countdown=2 ** self.request.retries)
    return note.status
