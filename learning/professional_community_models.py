from django.db import models
from django.core.validators import MinValueValidator, MaxValueValidator


class ProfessionalDiscussion(models.Model):
    enrollment = models.ForeignKey(
        "learning.Enrollment",
        on_delete=models.CASCADE,
    )
    lesson = models.ForeignKey(
        "learning.Lesson",
        on_delete=models.CASCADE,
        related_name="professional_discussions",
    )
    title = models.CharField(max_length=200)
    content = models.TextField()
    is_visible = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title


class ProfessionalDiscussionReply(models.Model):
    discussion = models.ForeignKey(
        ProfessionalDiscussion,
        on_delete=models.CASCADE,
        related_name="replies",
    )
    enrollment = models.ForeignKey(
        "learning.Enrollment",
        on_delete=models.CASCADE,
    )
    content = models.TextField()
    is_visible = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]


class ProfessionalLessonReview(models.Model):
    enrollment = models.ForeignKey(
        "learning.Enrollment",
        on_delete=models.CASCADE,
    )
    lesson = models.ForeignKey(
        "learning.Lesson",
        on_delete=models.CASCADE,
        related_name="professional_reviews",
    )
    rating = models.PositiveSmallIntegerField(
        validators=[
            MinValueValidator(1),
            MaxValueValidator(5),
        ]
    )
    content = models.TextField(blank=True)
    is_visible = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["enrollment", "lesson"],
                name="unique_professional_lesson_review",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    rating__gte=1,
                    rating__lte=5,
                ),
                name="professional_review_rating_range",
            ),
        ]


class ProfessionalAnnouncement(models.Model):
    course = models.ForeignKey(
        "learning.Course",
        on_delete=models.CASCADE,
        related_name="professional_announcements",
    )
    lesson = models.ForeignKey(
        "learning.Lesson",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
    )
    title = models.CharField(max_length=200)
    content = models.TextField()
    is_pinned = models.BooleanField(default=False)
    is_published = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-is_pinned", "-created_at"]

    def __str__(self):
        return self.title
