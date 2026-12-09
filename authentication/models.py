from django.contrib.auth.models import (
    AbstractBaseUser,
    BaseUserManager,
    PermissionsMixin,
)
from django.db import models
from django.utils import timezone


class UserManager(BaseUserManager):

    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError("Email address is required.")

        email = self.normalize_email(email)

        user = self.model(
            email=email,
            **extra_fields,
        )

        user.set_password(password)
        user.save(using=self._db)

        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("role", User.Role.SUPER_ADMIN)
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)

        if extra_fields.get("is_staff") is not True:
            raise ValueError("Superuser must have is_staff=True.")

        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Superuser must have is_superuser=True.")

        return self.create_user(
            email=email,
            password=password,
            **extra_fields,
        )


class User(AbstractBaseUser, PermissionsMixin):

    class Role(models.TextChoices):
        SUPER_ADMIN = "SUPER_ADMIN", "Super Admin"
        ADMIN = "ADMIN", "Admin"
        MANAGER = "MANAGER", "Manager"
        STUDENT = "STUDENT", "Student"
        TEACHER = "TEACHER", "Teacher"
        STAFF = "STAFF", "Staff"
        CLIENT = "CLIENT", "Client"
        REFERRAL_PARTNER = "REFERRAL_PARTNER", "Referral Partner"

    email = models.EmailField(
        unique=True,
        db_index=True,
    )

    first_name = models.CharField(
        max_length=100,
    )

    last_name = models.CharField(
        max_length=100,
    )

    phone = models.CharField(
        max_length=30,
        blank=True,
    )

    address = models.TextField(
        blank=True,
    )

    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.CLIENT,
    )

    is_active = models.BooleanField(
        default=True,
    )

    # Allows access to Django admin.
    # This is separate from the application's role system.
    is_staff = models.BooleanField(
        default=False,
    )

    # Email ownership verification
    is_email_verified = models.BooleanField(
        default=False,
        db_index=True,
    )

    email_verified_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    date_joined = models.DateTimeField(
        default=timezone.now,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    def __str__(self):
        return f"{self.first_name} {self.last_name} ({self.email})"

    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}".strip()

    def is_admin(self):
        return self.role in [
            self.Role.SUPER_ADMIN,
            self.Role.ADMIN,
        ]

    def is_manager(self):
        return self.role == self.Role.MANAGER

    def is_staff_user(self):
        return self.role == self.Role.STAFF

    def is_client(self):
        return self.role == self.Role.CLIENT

class EmailVerificationOTP(models.Model):

    class Purpose(models.TextChoices):
        EMAIL_VERIFICATION = (
            "EMAIL_VERIFICATION",
            "Email Verification",
        )
        PASSWORD_RESET = (
            "PASSWORD_RESET",
            "Password Reset",
        )
        EMAIL_CHANGE = (
            "EMAIL_CHANGE",
            "Email Change",
        )

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="email_verification_otps",
    )

    email = models.EmailField()

    purpose = models.CharField(
        max_length=30,
        choices=Purpose.choices,
        default=Purpose.EMAIL_VERIFICATION,
    )

    code_hash = models.CharField(
        max_length=128,
    )

    attempts = models.PositiveSmallIntegerField(
        default=0,
    )

    max_attempts = models.PositiveSmallIntegerField(
        default=5,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    expires_at = models.DateTimeField()

    sent_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    consumed_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    invalidated_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    class Meta:
        ordering = ["-created_at"]

        indexes = [
            models.Index(
                fields=["user", "purpose", "created_at"],
                name="auth_otp_user_purpose_idx",
            ),
            models.Index(
                fields=["expires_at"],
                name="auth_otp_expiry_idx",
            ),
        ]

        constraints = [
            models.UniqueConstraint(
                fields=["user", "purpose"],
                condition=models.Q(
                    consumed_at__isnull=True,
                    invalidated_at__isnull=True,
                ),
                name="auth_unique_active_otp",
            ),
        ]

    @property
    def is_expired(self):
        return timezone.now() >= self.expires_at

    @property
    def is_usable(self):
        return (
            self.sent_at is not None
            and self.consumed_at is None
            and self.invalidated_at is None
            and not self.is_expired
            and self.attempts < self.max_attempts
        )

    def __str__(self):
        return (
            f"OTP {self.pk} | "
            f"User {self.user_id} | "
            f"{self.purpose}"
        )

from .academy_security_models import AcademySecurity, AcademyTrustedDevice, AcademyLoginChallenge


# FTA_ACADEMY_SESSION_MODEL_V1
from .academy_session_models import AcademySession

from .account_models import AccountPreferences, AccountChallenge, AccountAudit
