from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.auth.models import PermissionsMixin
from django.db import models
from django.db.models import Q
from django.utils import timezone

from apps.core.models import UUIDModel


class UserManager(BaseUserManager):
    use_in_migrations = True

    def create_user(self, email=None, phone=None, password=None, **extra_fields):
        if not email and not phone:
            raise ValueError("Enter an email or a phone number.")
        user = self.model(email=email, phone=phone, **extra_fields)
        user.set_password(password)  # stores a hash, never the password
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields["is_staff"] = True
        extra_fields["is_superuser"] = True
        extra_fields["is_platform_admin"] = True
        return self.create_user(email=email, password=password, **extra_fields)

    def get_by_natural_key(self, email):
        return self.get(email=email.lower())


class User(UUIDModel, AbstractBaseUser, PermissionsMixin):
    email = models.EmailField(unique=True, null=True, blank=True)
    phone = models.CharField(max_length=16, unique=True, null=True, blank=True)
    full_name = models.CharField(max_length=150)
    is_platform_admin = models.BooleanField(default=False)
    is_staff = models.BooleanField(default=False)  # can open Django admin
    is_active = models.BooleanField(default=True)
    date_joined = models.DateTimeField(default=timezone.now)

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["full_name"]

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(email__isnull=False) | Q(phone__isnull=False),
                name="accounts_user_email_or_phone",
            ),
        ]

    def __str__(self):
        return self.email or self.phone or str(self.id)

    def clean(self):
        super().clean()
        self._tidy_contacts()

    def save(self, *args, **kwargs):
        self._tidy_contacts()
        super().save(*args, **kwargs)

    def _tidy_contacts(self):
        # Empty text becomes NULL, so "unique" works for missing values
        self.email = self.email.lower() if self.email else None
        self.phone = self.phone or None


class LoginThrottle(models.Model):
    """Tracks failed logins per login-id + IP for lockout (no secrets stored)."""

    key = models.CharField(max_length=255, unique=True)
    failed_attempts = models.PositiveSmallIntegerField(default=0)
    locked_until = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.key


class TwoFactorDevice(models.Model):
    """
    TOTP device for staff / platform admins.
    Secret is stored at rest; production should encrypt this column (later hardening).
    Recovery codes are stored as password hashes only.
    """

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name="two_factor",
    )
    secret = models.CharField(max_length=64)
    is_confirmed = models.BooleanField(default=False)
    recovery_code_hashes = models.JSONField(default=list, blank=True)
    confirmed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"2FA for {self.user_id} (confirmed={self.is_confirmed})"