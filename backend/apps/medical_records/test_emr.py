from io import BytesIO

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection, transaction

from apps.accounts.models import User
from apps.clinics.models import Clinic, ClinicMembership, Role
from apps.core.db import set_clinic_context
from apps.doctors.models import DoctorProfile
from apps.files.services import FileError, store_document
from apps.medical_records.models import EncounterStatus
from apps.medical_records.services import (
    EMRError,
    add_addendum,
    add_vitals,
    assert_signed_locked_raw,
    create_encounter,
    sign_encounter,
    update_draft_encounter,
)
from apps.patients.services import create_patient

pytestmark = pytest.mark.django_db


@pytest.fixture
def clinic():
    return Clinic.objects.create(name="EMR Clinic", code="EMR1")


@pytest.fixture
def doctor_user(clinic):
    u = User.objects.create_user(
        email="doc.emr@example.com", password="x", full_name="Doc EMR"
    )
    ClinicMembership.objects.create(user=u, clinic=clinic, role=Role.DOCTOR)
    return u


@pytest.fixture
def doctor(clinic, doctor_user):
    with transaction.atomic():
        set_clinic_context(clinic.id)
        return DoctorProfile.objects.create(
            clinic=clinic, user=doctor_user, created_by=doctor_user
        )


@pytest.fixture
def patient(clinic, doctor_user):
    with transaction.atomic():
        set_clinic_context(clinic.id)
        return create_patient(
            clinic=clinic, actor=doctor_user, full_name="EMR Patient", phone="+919911111111"
        )


def test_signed_note_locked_service_and_sql(clinic, doctor_user, doctor, patient):
    with transaction.atomic():
        set_clinic_context(clinic.id)
        enc = create_encounter(
            clinic=clinic,
            actor=doctor_user,
            patient=patient,
            doctor=doctor,
            clinic_roles=frozenset({Role.DOCTOR}),
            chief_complaint="fever",
            plan="rest",
        )
        sign_encounter(
            clinic=clinic,
            actor=doctor_user,
            encounter_id=enc.id,
            clinic_roles=frozenset({Role.DOCTOR}),
        )
        with pytest.raises(EMRError):
            update_draft_encounter(
                clinic=clinic, actor=doctor_user, encounter_id=enc.id, plan="changed"
            )
        with pytest.raises(Exception):
            with transaction.atomic():
                assert_signed_locked_raw(enc.id)


def test_addendum_after_sign(clinic, doctor_user, doctor, patient):
    with transaction.atomic():
        set_clinic_context(clinic.id)
        enc = create_encounter(
            clinic=clinic,
            actor=doctor_user,
            patient=patient,
            doctor=doctor,
            clinic_roles=frozenset({Role.DOCTOR}),
        )
        sign_encounter(
            clinic=clinic,
            actor=doctor_user,
            encounter_id=enc.id,
            clinic_roles=frozenset({Role.DOCTOR}),
        )
        addendum = add_addendum(
            clinic=clinic, actor=doctor_user, encounter_id=enc.id, text="Follow-up note"
        )
        assert addendum.text == "Follow-up note"
        enc.refresh_from_db()
        assert enc.status == EncounterStatus.SIGNED


def test_vital_range_rejected(clinic, doctor_user, doctor, patient):
    with transaction.atomic():
        set_clinic_context(clinic.id)
        enc = create_encounter(
            clinic=clinic,
            actor=doctor_user,
            patient=patient,
            doctor=doctor,
            clinic_roles=frozenset({Role.DOCTOR}),
        )
        with pytest.raises(Exception):
            add_vitals(
                clinic=clinic,
                actor=doctor_user,
                encounter_id=enc.id,
                pulse=500,
            )


def test_upload_rejects_bad_type_and_path(clinic, doctor_user, patient):
    with transaction.atomic():
        set_clinic_context(clinic.id)
        with pytest.raises(FileError):
            store_document(
                clinic=clinic,
                actor=doctor_user,
                patient=patient,
                upload=SimpleUploadedFile("note.exe", b"MZ", content_type="application/octet-stream"),
            )
        doc = store_document(
            clinic=clinic,
            actor=doctor_user,
            patient=patient,
            upload=SimpleUploadedFile(
                "../evil.pdf", b"%PDF-1.4 demo", content_type="application/pdf"
            ),
        )
        assert ".." not in doc.storage_key
        assert doc.original_name == "evil.pdf"
