"""Official educational publication registry."""

import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q


class EducationalPublication(models.Model):

    class Status(models.TextChoices):

        APPROVED = "approved", "Approved"
        PUBLISHED = "published", "Published"
        WITHDRAWN = "withdrawn", "Withdrawn"
        SUPERSEDED = "superseded", "Superseded"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    document = models.ForeignKey(
        "media_studio.EducationalDocument",
        on_delete=models.PROTECT,
        related_name="publications",
    )

    pdf_export = models.ForeignKey(
        "media_studio.EducationalDocumentExport",
        on_delete=models.PROTECT,
        related_name="publications",
    )

    source_revision = models.PositiveIntegerField()

    title = models.CharField(max_length=255)

    programme = models.CharField(
        max_length=20,
        choices=[
            ("academic", "Academic"),
            ("professional", "Professional"),
        ],
    )

    lesson_id = models.PositiveBigIntegerField()

    resource_id = models.PositiveBigIntegerField(
        null=True,
        blank=True,
    )

    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="approved_educational_publications",
    )

    approved_at = models.DateTimeField(auto_now_add=True)

    published_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    withdrawn_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.APPROVED,
    )

    storage_key = models.CharField(
        max_length=500,
        blank=True,
    )

    checksum = models.CharField(max_length=64)

    page_count = models.PositiveIntegerField()

    file_size = models.PositiveBigIntegerField()

    approval_notes = models.TextField(blank=True)

    curriculum_snapshot = models.JSONField(default=dict)

    verification = models.JSONField(default=dict)

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:

        ordering = ["-approved_at"]

        constraints = [

            models.UniqueConstraint(
                fields=["document", "source_revision"],
                name="unique_educational_publication_revision",
            ),

            models.UniqueConstraint(
                fields=["document"],
                condition=Q(status="published"),
                name="unique_active_educational_publication",
            ),

        ]

        indexes = [

            models.Index(
                fields=["programme", "lesson_id", "status"],
                name="edu_pub_lesson_status_idx",
            ),

        ]

    def __str__(self):

        return f"{self.title} — Revision {self.source_revision}"


class EducationalPublicationEvent(models.Model):

    publication = models.ForeignKey(
        EducationalPublication,
        on_delete=models.PROTECT,
        related_name="events",
    )

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
    )

    action = models.CharField(max_length=40)

    details = models.JSONField(default=dict)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:

        ordering = ["-created_at"]
