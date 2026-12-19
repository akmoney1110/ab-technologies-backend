from django.conf import settings
from django.db import models

from media_studio.models import BaseRecord


class EducationalBatch(BaseRecord):

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="educational_batches",
    )

    title = models.CharField(max_length=255)
    project_ids = models.JSONField(default=list)
    parameters = models.JSONField(default=dict)
    results = models.JSONField(default=list)

    status = models.CharField(
        max_length=20,
        default="queued",
        db_index=True,
    )

    progress = models.PositiveIntegerField(default=0)
    completed_count = models.PositiveIntegerField(default=0)
    failed_count = models.PositiveIntegerField(default=0)

    stage = models.CharField(max_length=255, blank=True)
    task_id = models.CharField(max_length=255, blank=True)
    error_message = models.TextField(blank=True)

    started_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:

        ordering = ["-created_at"]

        constraints = [
            models.UniqueConstraint(
                fields=["owner"],
                condition=models.Q(
                    status__in=["queued", "processing"]
                ),
                name="unique_active_educational_batch",
            )
        ]
