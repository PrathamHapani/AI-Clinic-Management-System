import pytest
from django.db import IntegrityError, transaction

from apps.accounts.models import User

pytestmark = pytest.mark.django_db  # allows database access


def test_email_is_lowercased_and_password_is_hashed():
    user = User.objects.create_user(
        email="Doc@Example.com", password="S3cret-pass!", full_name="Dr A"
    )
    assert user.email == "doc@example.com"
    assert user.password != "S3cret-pass!"
    assert user.check_password("S3cret-pass!")


def test_user_needs_email_or_phone():
    with pytest.raises(ValueError):
        User.objects.create_user(password="x", full_name="No contact")


def test_phone_only_user_is_allowed():
    user = User.objects.create_user(
        phone="+919999999999", password="x", full_name="Phone User"
    )
    assert user.email is None


def test_duplicate_email_is_rejected():
    User.objects.create_user(email="a@example.com", password="x", full_name="A")
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            User.objects.create_user(email="a@example.com", password="x", full_name="B")


def test_database_blocks_user_without_contact():
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            User.objects.create(full_name="Ghost")


def test_superuser_flags():
    user = User.objects.create_superuser(
        email="root@example.com", password="x", full_name="Root"
    )
    assert user.is_staff and user.is_superuser and user.is_platform_admin