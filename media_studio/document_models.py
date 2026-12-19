from django.db import models

from media_studio.models import (
    BaseRecord,
    AcademyProductionProject,
)


class EducationalDocument(BaseRecord):

    project = models.ForeignKey(
        AcademyProductionProject,
        on_delete=models.CASCADE,
        related_name="educational_documents",
    )

    title = models.CharField(max_length=255)

    content = models.JSONField(default=dict)

    illustrations = models.JSONField(default=dict)

    settings = models.JSONField(default=dict)

    revision = models.PositiveIntegerField(default=1)

    status = models.CharField(
        max_length=20,
        choices=[
            ("draft", "Draft"),
            ("review", "Under Review"),
            ("approved", "Approved"),
        ],
        default="draft",
    )

    class Meta:
        app_label = "media_studio"
        ordering = ["-updated_at"]


class EducationalDocumentVersion(BaseRecord):

    document = models.ForeignKey(
        EducationalDocument,
        on_delete=models.CASCADE,
        related_name="versions",
    )

    revision = models.PositiveIntegerField()

    snapshot = models.JSONField(default=dict)

    class Meta:
        app_label = "media_studio"
        ordering = ["-revision"]

        constraints = [
            models.UniqueConstraint(
                fields=["document", "revision"],
                name="unique_educational_document_revision",
            )
        ]


class EducationalDocumentExport(BaseRecord):

    document = models.ForeignKey(
        EducationalDocument,
        on_delete=models.CASCADE,
        related_name="pdf_exports",
    )

    source_revision = models.PositiveIntegerField()

    storage_key = models.CharField(max_length=500)

    page_count = models.PositiveIntegerField(default=0)

    file_size = models.PositiveBigIntegerField(default=0)

    metadata = models.JSONField(default=dict)

    class Meta:
        app_label = "media_studio"
        ordering = ["-created_at"]
