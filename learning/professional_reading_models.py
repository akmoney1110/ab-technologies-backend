"""First Tech Academy — Independent professional reading evidence."""

from django.db import models
from django.core.validators import MaxValueValidator


class ProfessionalReadingEvidence(models.Model):

    enrollment = models.ForeignKey(
        "learning.Enrollment",
        on_delete=models.PROTECT,
        related_name="professional_reading_evidence",
    )

    lesson = models.ForeignKey(
        "learning.Lesson",
        on_delete=models.PROTECT,
        related_name="professional_reading_evidence",
    )

    is_preview = models.BooleanField(
        default=False,
        db_index=True,
    )

    progress_percentage = models.PositiveSmallIntegerField(
        default=0,
        validators=[MaxValueValidator(100)],
    )

    started_at = models.DateTimeField(
        auto_now_add=True,
    )

    completed_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:

        ordering = ["lesson_id"]

        constraints = [

            models.UniqueConstraint(
                fields=[
                    "enrollment",
                    "lesson",
                    "is_preview",
                ],
                name="pro_reading_unique_environment",
            ),

            models.CheckConstraint(
                condition=models.Q(
                    progress_percentage__lte=100
                ),
                name="pro_reading_valid_percentage",
            ),

            models.CheckConstraint(
                condition=(
                    models.Q(
                        progress_percentage=100,
                        completed_at__isnull=False,
                    )
                    |
                    models.Q(
                        progress_percentage__lt=100,
                        completed_at__isnull=True,
                    )
                ),
                name="pro_reading_completion_consistent",
            ),

        ]

    def __str__(self):

        return (
            f"Enrollment {self.enrollment_id} | "
            f"Lesson {self.lesson_id} | "
            f"{self.progress_percentage}%"
        )
