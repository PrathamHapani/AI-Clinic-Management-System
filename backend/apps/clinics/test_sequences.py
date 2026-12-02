import pytest

from apps.accounts.models import User
from apps.clinics.models import Clinic
from apps.clinics.services import next_number

pytestmark = pytest.mark.django_db


def test_next_number_increments_with_row_lock():
    user = User.objects.create_user(email="seq@example.com", password="x", full_name="Seq")
    clinic = Clinic.objects.create(name="Seq Clinic", code="SEQ1")
    assert next_number(clinic=clinic, kind="invoice", period="2026", created_by=user) == 1
    assert next_number(clinic=clinic, kind="invoice", period="2026", created_by=user) == 2
    assert next_number(clinic=clinic, kind="mrn", period="", created_by=user) == 1
