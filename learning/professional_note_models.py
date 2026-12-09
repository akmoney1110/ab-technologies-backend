from django.db import models


class ProfessionalStudentNote(models.Model):
    enrollment = models.ForeignKey(
        "learning.Enrollment",
        on_delete=models.CASCADE,
        related_name="professional_student_notes",
    )

    lesson = models.ForeignKey(
        "learning.Lesson",
        on_delete=models.CASCADE,
        related_name="professional_student_notes",
    )

    title = models.CharField(max_length=200)

    content = models.TextField()

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at", "-pk"]

    def __str__(self):
        return self.title
