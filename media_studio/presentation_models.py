from django.db import models

from media_studio.models import BaseRecord


class EducationalPresentation(BaseRecord):

    document = models.ForeignKey(
        "media_studio.EducationalDocument",
        on_delete=models.CASCADE,
        related_name="presentations",
    )

    title = models.CharField(max_length=255)
    source_revision = models.PositiveIntegerField()
    storage_key = models.CharField(max_length=500)
    slide_count = models.PositiveIntegerField(default=0)
    figure_count = models.PositiveIntegerField(default=0)
    file_size = models.PositiveBigIntegerField(default=0)
    metadata = models.JSONField(default=dict)

    class Meta:

        ordering = ["-created_at"]

        constraints = [
            models.UniqueConstraint(
                fields=["document", "source_revision"],
                name="unique_educational_presentation_revision",
            ),
        ]

    def __str__(self):
        return self.title
