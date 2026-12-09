import uuid

from django.conf import settings
from django.db import models
from django.core.exceptions import ValidationError


def professional_room_name():
    return f"fta-professional-{uuid.uuid4().hex}"


class ProfessionalLabExercise(models.Model):
    lesson = models.ForeignKey(
        "learning.Lesson",
        on_delete=models.CASCADE,
        related_name="professional_lab_exercises",
    )

    title = models.CharField(max_length=255)
    instructions = models.TextField()

    engine = models.CharField(max_length=100)

    configuration = models.JSONField(
        default=dict,
        blank=True,
    )

    starter_data = models.JSONField(
        default=dict,
        blank=True,
    )

    expected_outcome = models.JSONField(
        default=dict,
        blank=True,
    )

    order = models.PositiveIntegerField(default=1)
    is_published = models.BooleanField(default=False)

    class Meta:
        ordering = ["order", "pk"]

    def __str__(self):
        return self.title


class ProfessionalLabSession(models.Model):
    enrollment = models.ForeignKey(
        "learning.Enrollment",
        on_delete=models.CASCADE,
        related_name="professional_lab_sessions",
    )

    exercise = models.ForeignKey(
        ProfessionalLabExercise,
        on_delete=models.CASCADE,
        related_name="sessions",
    )

    workspace_state = models.JSONField(
        default=dict,
        blank=True,
    )

    is_completed = models.BooleanField(default=False)

    started_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    completed_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["enrollment", "exercise"],
                name="unique_professional_lab_session",
            ),
        ]

    def clean(self):
        super().clean()

        if self.enrollment_id and self.exercise_id:
            if (
                self.enrollment.course_id
                != self.exercise.lesson.module.course_id
            ):
                raise ValidationError(
                    "Exercise does not belong to the enrolled course."
                )


class ProfessionalLiveSession(models.Model):

    class Status(models.TextChoices):
        SCHEDULED = "SCHEDULED", "Scheduled"
        LIVE = "LIVE", "Live"
        COMPLETED = "COMPLETED", "Completed"
        CANCELLED = "CANCELLED", "Cancelled"

    course = models.ForeignKey(
        "learning.Course",
        on_delete=models.PROTECT,
        related_name="professional_live_sessions",
    )

    lesson = models.ForeignKey(
        "learning.Lesson",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
    )

    teacher = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="professional_classes_taught",
    )

    title = models.CharField(max_length=255)
    description = models.TextField(blank=True)

    room_name = models.CharField(
        max_length=150,
        unique=True,
        default=professional_room_name,
        editable=False,
    )

    scheduled_start = models.DateTimeField()
    scheduled_end = models.DateTimeField()

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.SCHEDULED,
    )

    allow_student_microphone = models.BooleanField(default=True)
    allow_student_camera = models.BooleanField(default=True)
    allow_student_screen_share = models.BooleanField(default=False)
    chat_enabled = models.BooleanField(default=True)

    recording_url = models.URLField(blank=True)

    is_published = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["scheduled_start"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(
                    scheduled_end__gt=models.F("scheduled_start")
                ),
                name="professional_live_valid_schedule",
            ),
        ]

    def clean(self):
        super().clean()

        if self.scheduled_start and self.scheduled_end:
            if self.scheduled_end <= self.scheduled_start:
                raise ValidationError(
                    "End time must be after start time."
                )

        if self.lesson_id and self.course_id:
            if self.lesson.module.course_id != self.course_id:
                raise ValidationError(
                    "Lesson must belong to the selected course."
                )

    def __str__(self):
        return self.title


class ProfessionalLiveParticipant(models.Model):
    session = models.ForeignKey(
        ProfessionalLiveSession,
        on_delete=models.CASCADE,
        related_name="participants",
    )

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
    )

    enrollment = models.ForeignKey(
        "learning.Enrollment",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
    )

    joined_at = models.DateTimeField(auto_now_add=True)

    left_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    duration_seconds = models.PositiveIntegerField(default=0)

    is_removed = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["session", "user"],
                name="unique_professional_live_participant",
            ),
        ]


class ProfessionalLiveChatMessage(models.Model):
    session = models.ForeignKey(
        ProfessionalLiveSession,
        on_delete=models.CASCADE,
        related_name="chat_messages",
    )

    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
    )

    message = models.TextField(max_length=5000)
    is_deleted = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "pk"]
