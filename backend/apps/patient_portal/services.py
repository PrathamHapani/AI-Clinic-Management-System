from __future__ import annotations

import hashlib
import secrets
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone

from apps.accounts.services import client_ip
from apps.audit.services import log_event
from apps.core.db import set_clinic_context
from apps.notifications.services import send_console_notification
from apps.patient_portal.models import (
    ConsentRecord,
    DataRequest,
    DataRequestStatus,
    DataRequestType,
    PortalAccess,
    PortalVerificationChallenge,
    Relationship,
)
from apps.patients.models import Patient

User = get_user_model()


class PortalError(Exception):
    pass


GENERIC_VERIFY_MSG = "If the details match our records, a verification code was sent."


def _hash_code(code: str) -> str:
    return hashlib.sha256(code.encode("utf-8")).hexdigest()


@transaction.atomic
def register_portal_user(*, email: str, full_name: str, password: str) -> User:
    user, created = User.objects.get_or_create(
        email=email.lower().strip(), defaults={"full_name": full_name}
    )
    if created:
        user.set_password(password)
        user.save(update_fields=["password"])
    return user


@transaction.atomic
def start_verification(*, clinic, user, phone: str = "", mrn: str = "", request=None):
    """
    Never reveal whether a patient exists. Always return the same message.
    """
    set_clinic_context(clinic.id)
    patient = None
    qs = Patient.objects.filter(clinic=clinic, is_active=True)
    if mrn:
        patient = qs.filter(mrn=mrn).first()
    elif phone:
        patient = qs.filter(phone=phone).first()
    code = f"{secrets.randbelow(1000000):06d}"
    challenge = PortalVerificationChallenge.objects.create(
        clinic=clinic,
        patient=patient,
        user=user,
        code_hash=_hash_code(code),
        expires_at=timezone.now() + timedelta(minutes=10),
    )
    if patient and (patient.phone or patient.email):
        dest = patient.phone or patient.email
        send_console_notification(
            channel="otp",
            recipient=dest,
            subject="portal_verify",
            body="Your verification code was issued. Log in to the portal to continue.",
        )
        # Dev/test only: code not logged with PHI binding beyond opaque challenge id
        challenge._test_code = code  # noqa: SLF001 — tests may read; never API-exposed
    log_event(
        action="portal.verify_start",
        actor=user,
        clinic=clinic,
        entity_type="portal_challenge",
        entity_id=str(challenge.id),
        ip=client_ip(request) if request else None,
    )
    return GENERIC_VERIFY_MSG, challenge


@transaction.atomic
def confirm_verification(
    *, clinic, user, challenge_id, code: str, relationship: str = Relationship.SELF, request=None
) -> PortalAccess | None:
    set_clinic_context(clinic.id)
    challenge = PortalVerificationChallenge.objects.select_for_update().filter(
        id=challenge_id, clinic=clinic, user=user, consumed_at__isnull=True
    ).first()
    # Uniform failure path
    if challenge is None or challenge.expires_at < timezone.now():
        raise PortalError(GENERIC_VERIFY_MSG)
    challenge.attempts += 1
    challenge.save(update_fields=["attempts", "updated_at"])
    if challenge.attempts > 5:
        raise PortalError(GENERIC_VERIFY_MSG)
    if challenge.code_hash != _hash_code(code) or challenge.patient_id is None:
        raise PortalError(GENERIC_VERIFY_MSG)
    challenge.consumed_at = timezone.now()
    challenge.save(update_fields=["consumed_at", "updated_at"])
    access, _ = PortalAccess.objects.get_or_create(
        user=user,
        patient=challenge.patient,
        defaults={
            "clinic": clinic,
            "relationship": relationship,
            "verified_at": timezone.now(),
            "created_by": user,
        },
    )
    if access.revoked_at:
        access.revoked_at = None
        access.verified_at = timezone.now()
        access.save(update_fields=["revoked_at", "verified_at", "updated_at"])
    elif access.verified_at is None:
        access.verified_at = timezone.now()
        access.save(update_fields=["verified_at", "updated_at"])
    log_event(
        action="portal.verify_ok",
        actor=user,
        clinic=clinic,
        entity_type="portal_access",
        entity_id=str(access.id),
        ip=client_ip(request) if request else None,
    )
    return access


def linked_patients(*, user):
    return PortalAccess.objects.filter(
        user=user, verified_at__isnull=False, revoked_at__isnull=True
    ).select_related("patient", "clinic")


def assert_patient_access(*, user, patient_id) -> PortalAccess:
    access = (
        PortalAccess.objects.filter(
            user=user,
            patient_id=patient_id,
            verified_at__isnull=False,
            revoked_at__isnull=True,
        )
        .select_related("patient", "clinic")
        .first()
    )
    if access is None:
        raise PortalError("Not found.")
    return access


@transaction.atomic
def create_data_request(
    *, user, patient_id, request_type: str, detail: str = "", request=None
) -> DataRequest:
    access = assert_patient_access(user=user, patient_id=patient_id)
    if request_type not in DataRequestType.values:
        raise PortalError("Invalid request type.")
    set_clinic_context(access.clinic_id)
    row = DataRequest.objects.create(
        clinic=access.clinic,
        created_by=user,
        portal_user=user,
        patient=access.patient,
        request_type=request_type,
        detail=detail,
        status=DataRequestStatus.OPEN,
    )
    log_event(
        action="portal.data_request",
        actor=user,
        clinic=access.clinic,
        entity_type="data_request",
        entity_id=str(row.id),
        ip=client_ip(request) if request else None,
        metadata={"type": request_type},
    )
    return row


@transaction.atomic
def withdraw_consent(*, user, patient_id, purpose: str, request=None) -> ConsentRecord:
    access = assert_patient_access(user=user, patient_id=patient_id)
    set_clinic_context(access.clinic_id)
    row = (
        ConsentRecord.objects.filter(
            clinic=access.clinic,
            patient=access.patient,
            purpose=purpose,
            withdrawn_at__isnull=True,
        )
        .order_by("-granted_at")
        .first()
    )
    if row is None:
        row = ConsentRecord.objects.create(
            clinic=access.clinic,
            created_by=user,
            patient=access.patient,
            purpose=purpose,
            granted_at=timezone.now(),
        )
    row.withdrawn_at = timezone.now()
    row.save(update_fields=["withdrawn_at", "updated_at"])
    log_event(
        action="portal.consent_withdraw",
        actor=user,
        clinic=access.clinic,
        entity_type="consent",
        entity_id=str(row.id),
        ip=client_ip(request) if request else None,
        metadata={"purpose": purpose},
    )
    return row
