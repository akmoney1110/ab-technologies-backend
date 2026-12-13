from django.conf import settings
from django.db import models
from django.core.exceptions import ValidationError


class ProfessionalTeachingAssignment(models.Model):

    teacher = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="professional_teaching_assignments",
    )

    course = models.ForeignKey(
        "learning.Course",
        on_delete=models.PROTECT,
        related_name="professional_teaching_assignments",
    )

    assigned_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_professional_teaching_assignments",
    )

    can_manage_lessons = models.BooleanField(default=True)
    can_host_live_classes = models.BooleanField(default=True)
    can_manage_practicals = models.BooleanField(default=True)
    can_manage_assessments = models.BooleanField(default=False)
    can_grade_submissions = models.BooleanField(default=True)
    can_manage_announcements = models.BooleanField(default=True)

    is_active = models.BooleanField(default=True)

    assigned_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["course_id", "teacher_id"]

        constraints = [
            models.UniqueConstraint(
                fields=["teacher", "course"],
                name="unique_professional_course_teacher",
            ),
        ]

    def clean(self):
        super().clean()

        if self.teacher_id:
            role = str(
                getattr(self.teacher, "role", "")
            ).upper()

            if role != "TEACHER":
                raise ValidationError({
                    "teacher": "Select an authorized teacher account."
                })

            if not self.teacher.is_active:
                raise ValidationError({
                    "teacher": "This teacher account is inactive."
                })


        # FTA_TEACHING_AUTHORIZATION_PROFESSIONAL_V1
        from learning.services.faculty_teaching_authorization import (
            validate_teaching_appointment,
        )

        validate_teaching_appointment(
            self,
            "PROFESSIONAL",
        )

    def save(self, *args, **kwargs):

        from learning.services.faculty_teaching_authorization import (
            validate_teaching_appointment,
        )

        validate_teaching_appointment(
            self,
            "PROFESSIONAL",
        )

        return super().save(*args, **kwargs)


    def __str__(self):
        return f"{self.teacher} - {self.course}"
