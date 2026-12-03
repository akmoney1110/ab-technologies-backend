
import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone


class AcademySession(models.Model):

    class State(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        LOCKED = "LOCKED", "Locked"
        REVOKED = "REVOKED", "Revoked"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="academy_sessions",
    )

    state = models.CharField(
        max_length=12,
        choices=State.choices,
        default=State.ACTIVE,
        db_index=True,
    )

    password_stamp = models.CharField(max_length=64)

    created_at = models.DateTimeField(
        default=timezone.now
    )

    last_activity_at = models.DateTimeField(
        default=timezone.now
    )

    expires_at = models.DateTimeField(db_index=True)

    locked_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    revoked_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    lock_reason = models.CharField(
        max_length=32,
        blank=True,
        default="",
    )

    refresh_jti = models.CharField(
        max_length=255,
        blank=True,
        default="",
    )

    revision = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["user", "state"]),
        ]

    def __str__(self):
        return f"{self.user_id} | {self.state}"
