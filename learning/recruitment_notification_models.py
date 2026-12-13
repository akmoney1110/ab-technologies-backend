from django.db import models
from django.utils import timezone


class RecruitmentNotification(models.Model):

    application = models.ForeignKey(
        "learning.TeacherApplication",
        on_delete=models.PROTECT,
        related_name="notifications",
    )

    event = models.CharField(max_length=40)

    event_key = models.CharField(
        max_length=180,
        unique=True,
    )

    recipient = models.EmailField()

    subject = models.CharField(max_length=255)

    body = models.TextField()

    status = models.CharField(
        max_length=20,
        default="PENDING",
        choices=[
            ("PENDING", "Pending"),
            ("PROCESSING", "Processing"),
            ("ACCEPTED", "Accepted by email provider"),
            ("FAILED", "Failed"),
            ("SUPPRESSED", "Suppressed"),
        ],
        db_index=True,
    )

    attempts = models.PositiveIntegerField(default=0)

    last_error = models.TextField(blank=True)

    provider_id = models.CharField(
        max_length=255,
        blank=True,
    )

    next_attempt_at = models.DateTimeField(
        default=timezone.now,
        db_index=True,
    )

    sent_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        app_label = "learning"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.recipient} — {self.event}"
