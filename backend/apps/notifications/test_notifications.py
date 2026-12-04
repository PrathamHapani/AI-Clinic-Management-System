import pytest
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import User
from apps.clinics.models import Clinic, ClinicMembership, Role
from apps.core.db import set_clinic_context
from apps.notifications.models import ChannelPreference, Notification, NotificationStatus
from apps.notifications.providers import FakeProvider
from apps.notifications.services import (
    deliver_notification,
    enqueue_notification,
    queue_appointment_reminder,
    verify_webhook_signature,
)
from apps.patients.services import create_patient
from apps.staff.models import StaffProfile

pytestmark = pytest.mark.django_db


def test_dedupe_and_opt_out():
    FakeProvider.sent.clear()
    clinic = Clinic.objects.create(name="N C", code="NOTI1", timezone="Asia/Kolkata")
    admin = User.objects.create_user(email="admin.n@example.com", password="x", full_name="A")
    ClinicMembership.objects.create(user=admin, clinic=clinic, role=Role.CLINIC_ADMIN)
    with transaction.atomic():
        set_clinic_context(clinic.id)
        StaffProfile.objects.create(clinic=clinic, user=admin, created_by=admin)
        patient = create_patient(clinic=clinic, actor=admin, full_name="P", phone="+919933333333")
        ChannelPreference.objects.create(
            clinic=clinic,
            created_by=admin,
            patient=patient,
            channel="sms",
            opted_out_at=timezone.now(),
        )
        assert (
            enqueue_notification(
                clinic=clinic,
                channel="sms",
                subject="x",
                body="Your report is ready, log in to view.",
                dedupe_key="k1",
                recipient_patient=patient,
            )
            is None
        )
        ChannelPreference.objects.filter(clinic=clinic, patient=patient).update(opted_out_at=None)
        n1 = enqueue_notification(
            clinic=clinic,
            channel="sms",
            subject="x",
            body="Your report is ready, log in to view.",
            dedupe_key="k2",
            recipient_patient=patient,
        )
        n2 = enqueue_notification(
            clinic=clinic,
            channel="sms",
            subject="x",
            body="Your report is ready, log in to view.",
            dedupe_key="k2",
            recipient_patient=patient,
        )
        assert n1.id == n2.id
        deliver_notification(notification_id=n1.id)
        assert Notification.objects.get(id=n1.id).status == NotificationStatus.SENT
        queue_appointment_reminder(
            appointment_id="aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee",
            clinic_id=str(clinic.id),
            patient_ref=str(patient.id),
        )
    assert verify_webhook_signature(
        secret="s", payload=b"abc", signature=__import__("hmac")
        .new(b"s", b"abc", __import__("hashlib").sha256)
        .hexdigest()
    )
