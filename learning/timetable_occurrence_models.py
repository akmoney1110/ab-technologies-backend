from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q, F


class OfficialTimetableOccurrence(models.Model):

    class Status(models.TextChoices):
        SCHEDULED = "SCHEDULED", "Scheduled"
        CANCELLED = "CANCELLED", "Cancelled"
        MISSED = "MISSED", "Missed"
        COMPLETED = "COMPLETED", "Completed"

    timetable = models.ForeignKey(
        "learning.OfficialTimetableEntry",
        on_delete=models.PROTECT,
        related_name="occurrences",
    )

    occurrence_date = models.DateField()

    teacher = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="official_teaching_occurrences",
    )

    scheduled_start = models.DateTimeField()
    scheduled_end = models.DateTimeField()

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.SCHEDULED,
    )

    is_rescheduled = models.BooleanField(default=False)

    administrative_note = models.TextField(blank=True)

    academic_session = models.OneToOneField(
        "learning.AcademicLiveSession",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="official_occurrence",
    )

    professional_session = models.OneToOneField(
        "learning.ProfessionalLiveSession",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="official_occurrence",
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        app_label = "learning"

        verbose_name = "Official classroom occurrence"
        verbose_name_plural = "Official classroom occurrences"

        ordering = ["scheduled_start"]

        constraints = [
            models.UniqueConstraint(
                fields=["timetable", "occurrence_date"],
                name="fta_unique_timetable_occurrence",
            ),
            models.CheckConstraint(
                condition=Q(
                    scheduled_end__gt=F("scheduled_start")
                ),
                name="fta_occurrence_valid_time",
            ),
            models.CheckConstraint(
                condition=(
                    Q(academic_session__isnull=True)
                    | Q(professional_session__isnull=True)
                ),
                name="fta_occurrence_single_classroom",
            ),
        ]

        indexes = [
            models.Index(
                fields=["teacher", "scheduled_start"]
            ),
            models.Index(
                fields=["status", "scheduled_start"]
            ),
        ]

    def clean(self):
        super().clean()

        if self.scheduled_start and self.scheduled_end:
            if self.scheduled_end <= self.scheduled_start:
                raise ValidationError(
                    "Classroom end must be after its start."
                )

        if self.academic_session_id and self.professional_session_id:
            raise ValidationError(
                "An occurrence cannot have two classrooms."
            )

        if self.timetable_id:
            if (
                self.academic_session_id
                and self.timetable.programme != "ACADEMIC"
            ):
                raise ValidationError(
                    "Invalid academic classroom association."
                )

            if (
                self.professional_session_id
                and self.timetable.programme != "PROFESSIONAL"
            ):
                raise ValidationError(
                    "Invalid professional classroom association."
                )

    def __str__(self):
        return (
            f"{self.timetable.programme_name} | "
            f"{self.occurrence_date}"
        )
