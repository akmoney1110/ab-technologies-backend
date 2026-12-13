from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models, transaction
from django.db.models import Q


class OfficialTimetableEntry(models.Model):

    class Programme(models.TextChoices):
        ACADEMIC = "ACADEMIC", "Academic Forms"
        PROFESSIONAL = "PROFESSIONAL", "Professional Courses"

    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        PUBLISHED = "PUBLISHED", "Published"
        SUSPENDED = "SUSPENDED", "Suspended"
        ARCHIVED = "ARCHIVED", "Archived"

    DAYS = [
        (0, "Monday"),
        (1, "Tuesday"),
        (2, "Wednesday"),
        (3, "Thursday"),
        (4, "Friday"),
        (5, "Saturday"),
        (6, "Sunday"),
    ]

    programme = models.CharField(
        max_length=20,
        choices=Programme.choices,
    )

    level = models.ForeignKey(
        "learning.AcademicLevel",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        verbose_name="Form",
        related_name="official_timetable_entries",
    )

    term_number = models.PositiveSmallIntegerField(
        choices=[
            (1, "Term 1"),
            (2, "Term 2"),
            (3, "Term 3"),
        ],
        null=True,
        blank=True,
    )

    course = models.ForeignKey(
        "learning.Course",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="official_timetable_entries",
    )

    # FTA_TIMETABLE_SUBJECT_V1
    subject = models.ForeignKey(
        "learning.AcademicSubject",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="official_timetables",
    )

    teacher = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        limit_choices_to={
            "role": "TEACHER",
            "is_active": True,
        },
        related_name="official_timetable_entries",
    )

    title = models.CharField(
        max_length=200,
        blank=True,
    )

    day_of_week = models.PositiveSmallIntegerField(
        choices=DAYS,
    )

    start_time = models.TimeField()
    end_time = models.TimeField()

    effective_from = models.DateField()

    effective_until = models.DateField(
        null=True,
        blank=True,
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.DRAFT,
    )

    notes = models.TextField(blank=True)

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="created_official_timetables",
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        app_label = "learning"

        verbose_name = "Official timetable entry"
        verbose_name_plural = "Official timetable"

        ordering = [
            "day_of_week",
            "start_time",
        ]

        indexes = [
            models.Index(
                fields=["teacher", "day_of_week", "status"]
            ),
            models.Index(
                fields=["level", "term_number", "status"]
            ),
            models.Index(
                fields=["course", "status"]
            ),
        ]

        constraints = [
            models.CheckConstraint(
                condition=Q(
                    end_time__gt=models.F("start_time")
                ),
                name="fta_timetable_valid_time",
            ),
            models.CheckConstraint(
                condition=Q(day_of_week__range=(0, 6)),
                name="fta_timetable_valid_day",
            ),
            models.CheckConstraint(
                condition=(
                    Q(effective_until__isnull=True)
                    | Q(
                        effective_until__gte=models.F(
                            "effective_from"
                        )
                    )
                ),
                name="fta_timetable_valid_dates",
            ),
            models.CheckConstraint(
                condition=(
                    Q(
                        programme="ACADEMIC",
                        level__isnull=False,
                        term_number__isnull=False,
                        term_number__in=[1, 2, 3],
                        course__isnull=True,
                    )
                    | Q(
                        programme="PROFESSIONAL",
                        course__isnull=False,
                        level__isnull=True,
                        term_number__isnull=True,
                    )
                ),
                name="fta_timetable_valid_programme",
            ),
        ]

    @property
    def programme_name(self):
        if self.programme == self.Programme.ACADEMIC:
            return f"{self.level.name} - Term {self.term_number}"

        return str(self.course)

    def __str__(self):
        return (
            f"{self.programme_name} | "
            f"{self.get_day_of_week_display()} | "
            f"{self.start_time:%H:%M}"
        )

    def clean(self):
        from learning.models import AcademicSubject

        if self.programme == "ACADEMIC":

            if self.status == "PUBLISHED" and not self.subject_id:
                raise ValidationError({
                    "subject": "Select the official academic subject."
                })

            if self.subject_id and not AcademicSubject.objects.filter(
                pk=self.subject_id,
                term__level_id=self.level_id,
                term__term_number=self.term_number,
                term__curriculum__is_active=True,
            ).exists():
                raise ValidationError({
                    "subject": "Select a subject belonging to this Form, term and active curriculum."
                })

        elif self.subject_id:
            raise ValidationError({
                "subject": "Professional schedules cannot have an academic subject."
            })

        super().clean()

        from learning.models import (
            AcademicTerm,
            AcademicTermAppointment,
        )

        from learning.professional_faculty_models import (
            ProfessionalTeachingAssignment,
        )

        errors = {}

        if self.start_time and self.end_time:
            if self.end_time <= self.start_time:
                errors["end_time"] = (
                    "End time must be later than start time."
                )

        if self.effective_from and self.effective_until:
            if self.effective_until < self.effective_from:
                errors["effective_until"] = (
                    "End date cannot precede the start date."
                )

        if self.teacher_id:
            if (
                self.teacher.role != "TEACHER"
                or not self.teacher.is_active
            ):
                errors["teacher"] = (
                    "Select an active academy teacher."
                )

        if self.programme == self.Programme.ACADEMIC:

            if not self.level_id:
                errors["level"] = "Select a Form."

            if self.term_number not in (1, 2, 3):
                errors["term_number"] = "Select a valid term."

            if self.course_id:
                errors["course"] = (
                    "Academic schedules cannot have a professional course."
                )

            if self.level_id and self.term_number:
                if not AcademicTerm.objects.filter(
                    level_id=self.level_id,
                    term_number=self.term_number,
                ).exists():
                    errors["term_number"] = (
                        "This term does not exist for the selected Form."
                    )

            if (
                self.level_id
                and self.term_number
                and self.teacher_id
                and self.status == self.Status.PUBLISHED
            ):
                if not AcademicTermAppointment.objects.filter(
                    level_id=self.level_id,
                    term_number=self.term_number,
                    teacher_id=self.teacher_id,
                    is_active=True,
                ).exists():
                    errors["teacher"] = (
                        "This teacher is not officially appointed "
                        "to the selected Form and term."
                    )

        elif self.programme == self.Programme.PROFESSIONAL:

            if not self.course_id:
                errors["course"] = (
                    "Select a professional course."
                )

            if self.level_id or self.term_number is not None:
                errors["level"] = (
                    "Professional schedules cannot have a Form or term."
                )

            if (
                self.course_id
                and self.teacher_id
                and self.status == self.Status.PUBLISHED
            ):
                if not ProfessionalTeachingAssignment.objects.filter(
                    course_id=self.course_id,
                    teacher_id=self.teacher_id,
                    is_active=True,
                    can_host_live_classes=True,
                ).exists():
                    errors["teacher"] = (
                        "This teacher is not authorized to host "
                        "live classes for the selected course."
                    )

        if errors:
            raise ValidationError(errors)

        if (
            self.status != self.Status.PUBLISHED
            or not self.teacher_id
            or not self.start_time
            or not self.end_time
            or not self.effective_from
        ):
            return

        overlapping = type(self).objects.filter(
            status=self.Status.PUBLISHED,
            day_of_week=self.day_of_week,
            start_time__lt=self.end_time,
            end_time__gt=self.start_time,
        ).exclude(pk=self.pk)

        overlapping = overlapping.filter(
            Q(effective_until__isnull=True)
            | Q(effective_until__gte=self.effective_from)
        )

        if self.effective_until:
            overlapping = overlapping.filter(
                effective_from__lte=self.effective_until
            )

        if overlapping.filter(
            teacher_id=self.teacher_id
        ).exists():
            raise ValidationError({
                "teacher": (
                    "Scheduling conflict: this teacher already "
                    "has another class during this period."
                )
            })

        if self.programme == self.Programme.ACADEMIC:
            audience_conflict = overlapping.filter(
                programme=self.Programme.ACADEMIC,
                level_id=self.level_id,
                term_number=self.term_number,
            )
        else:
            audience_conflict = overlapping.filter(
                programme=self.Programme.PROFESSIONAL,
                course_id=self.course_id,
            )

        if audience_conflict.exists():
            raise ValidationError(
                "These students already have another "
                "scheduled class during this period."
            )

    @transaction.atomic
    def save(self, *args, **kwargs):
        from django.contrib.auth import get_user_model
        from learning.models import AcademicLevel, Course

        # Serialize schedule changes for the same teacher
        # and programme audience on databases supporting row locks.
        if self.teacher_id:
            get_user_model().objects.select_for_update().get(
                pk=self.teacher_id
            )

        if self.level_id:
            AcademicLevel.objects.select_for_update().get(
                pk=self.level_id
            )

        if self.course_id:
            Course.objects.select_for_update().get(
                pk=self.course_id
            )

        self.full_clean()
        return super().save(*args, **kwargs)
