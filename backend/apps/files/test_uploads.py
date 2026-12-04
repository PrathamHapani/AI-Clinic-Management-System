from io import BytesIO

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import transaction

from apps.accounts.models import User
from apps.clinics.models import Clinic, ClinicMembership, Role
from apps.core.db import set_clinic_context
from apps.files.models import Document
from apps.files.scanning import FakeScanner
from apps.files.services import FileError, open_document_for_download, store_document
from apps.patients.services import create_patient
from apps.staff.models import StaffProfile

pytestmark = pytest.mark.django_db


def _setup():
    clinic = Clinic.objects.create(name="File C", code="FILE1", timezone="Asia/Kolkata")
    user = User.objects.create_user(email="doc.file@example.com", password="x", full_name="Doc")
    ClinicMembership.objects.create(user=user, clinic=clinic, role=Role.DOCTOR)
    with transaction.atomic():
        set_clinic_context(clinic.id)
        StaffProfile.objects.create(clinic=clinic, user=user, created_by=user)
        patient = create_patient(
            clinic=clinic, actor=user, full_name="File Pat", phone="+919900000301"
        )
    return clinic, user, patient


def test_clean_upload_downloadable():
    clinic, user, patient = _setup()
    with transaction.atomic():
        set_clinic_context(clinic.id)
        upload = SimpleUploadedFile("note.pdf", b"%PDF-1.4 clean", content_type="application/pdf")
        doc = store_document(clinic=clinic, actor=user, patient=patient, upload=upload)
        assert doc.scan_status == Document.ScanStatus.CLEAN
        opened, path = open_document_for_download(
            clinic=clinic, actor=user, document_id=doc.id
        )
        assert opened.id == doc.id
        assert path.is_file()


def test_infected_not_downloadable():
    clinic, user, patient = _setup()
    with transaction.atomic():
        set_clinic_context(clinic.id)
        payload = FakeScanner.EICAR + b" more"
        upload = SimpleUploadedFile("bad.pdf", payload, content_type="application/pdf")
        doc = store_document(clinic=clinic, actor=user, patient=patient, upload=upload)
        assert doc.scan_status == Document.ScanStatus.REJECTED
        with pytest.raises(FileError):
            open_document_for_download(clinic=clinic, actor=user, document_id=doc.id)


def test_pending_not_downloadable():
    clinic, user, patient = _setup()
    with transaction.atomic():
        set_clinic_context(clinic.id)
        upload = SimpleUploadedFile("note.pdf", b"%PDF-1.4", content_type="application/pdf")
        doc = store_document(clinic=clinic, actor=user, patient=patient, upload=upload)
        doc.scan_status = Document.ScanStatus.PENDING
        doc.save(update_fields=["scan_status"])
        with pytest.raises(FileError):
            open_document_for_download(clinic=clinic, actor=user, document_id=doc.id)


def test_bad_type_and_oversized_and_path_trick():
    clinic, user, patient = _setup()
    with transaction.atomic():
        set_clinic_context(clinic.id)
        with pytest.raises(FileError):
            store_document(
                clinic=clinic,
                actor=user,
                patient=patient,
                upload=SimpleUploadedFile("x.exe", b"MZ", content_type="application/octet-stream"),
            )
        huge = SimpleUploadedFile(
            "big.pdf", b"x" * (11 * 1024 * 1024), content_type="application/pdf"
        )
        with pytest.raises(FileError):
            store_document(clinic=clinic, actor=user, patient=patient, upload=huge)
        tricky = SimpleUploadedFile(
            "../etc/passwd.pdf", b"%PDF-1.4", content_type="application/pdf"
        )
        doc = store_document(clinic=clinic, actor=user, patient=patient, upload=tricky)
        assert ".." not in doc.storage_key
        assert doc.original_name == "passwd.pdf"
