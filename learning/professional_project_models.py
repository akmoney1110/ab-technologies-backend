"""First Tech Academy — Professional final project models."""

import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q


class ProfessionalProject(models.Model):

    course = models.ForeignKey(
        "learning.Course",
        on_delete=models.PROTECT,
        related_name="final_projects",
    )

    title = models.CharField(max_length=255)

    version = models.PositiveIntegerField(default=1)

    description = models.TextField()

    instructions = models.TextField()

    objectives = models.JSONField(default=list, blank=True)

    deliverables = models.JSONField(default=list, blank=True)

    estimated_hours = models.PositiveIntegerField(default=40)

    passing_score = models.PositiveSmallIntegerField(default=60)

    is_published = models.BooleanField(default=False)

    published_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        app_label = "learning"

        ordering = ["course_id", "-version"]

        constraints = [
            models.UniqueConstraint(
                fields=["course", "version"],
                name="pro_project_course_version_unique",
            ),
            models.UniqueConstraint(
                fields=["course"],
                condition=Q(is_published=True),
                name="pro_project_one_published",
            ),
            models.CheckConstraint(
                condition=Q(
                    passing_score__gte=1,
                    passing_score__lte=100,
                ),
                name="pro_project_valid_pass_score",
            ),
            models.CheckConstraint(
                condition=Q(version__gte=1),
                name="pro_project_positive_version",
            ),
        ]

    def __str__(self):
        return f"{self.course} — {self.title} (v{self.version})"


class ProfessionalProjectCriterion(models.Model):

    project = models.ForeignKey(
        ProfessionalProject,
        on_delete=models.PROTECT,
        related_name="criteria",
    )

    title = models.CharField(max_length=255)

    description = models.TextField()

    maximum_marks = models.PositiveSmallIntegerField()

    is_mandatory = models.BooleanField(default=False)

    order = models.PositiveIntegerField(default=1)

    class Meta:
        app_label = "learning"

        ordering = ["order", "pk"]

        constraints = [
            models.UniqueConstraint(
                fields=["project", "order"],
                name="pro_project_criterion_order_unique",
            ),
            models.CheckConstraint(
                condition=Q(
                    maximum_marks__gte=1,
                    maximum_marks__lte=100,
                ),
                name="pro_project_criterion_valid_marks",
            ),
        ]

    def __str__(self):
        return self.title


class ProfessionalProjectSubmission(models.Model):

    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        SUBMITTED = "SUBMITTED", "Submitted"
        UNDER_REVIEW = "UNDER_REVIEW", "Under review"
        REVISION_REQUIRED = "REVISION_REQUIRED", "Revision required"
        APPROVED = "APPROVED", "Approved"

    reference = models.UUIDField(
        default=uuid.uuid4,
        unique=True,
        editable=False,
    )

    enrollment = models.ForeignKey(
        "learning.Enrollment",
        on_delete=models.PROTECT,
        related_name="project_submissions",
    )

    project = models.ForeignKey(
        ProfessionalProject,
        on_delete=models.PROTECT,
        related_name="submissions",
    )

    examination_attempt = models.ForeignKey(
        "learning.ProfessionalAssessmentAttempt",
        on_delete=models.PROTECT,
        related_name="project_submissions",
    )

    previous_submission = models.ForeignKey(
        "self",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="revisions",
    )

    revision_number = models.PositiveIntegerField(default=1)

    status = models.CharField(
        max_length=25,
        choices=Status.choices,
        default=Status.DRAFT,
        db_index=True,
    )

    project_snapshot = models.JSONField(default=dict)

    title = models.CharField(max_length=255, blank=True)

    summary = models.TextField(blank=True)

    implementation_notes = models.TextField(blank=True)

    repository_url = models.URLField(
        max_length=1000,
        blank=True,
    )

    demonstration_url = models.URLField(
        max_length=1000,
        blank=True,
    )

    evidence = models.JSONField(default=dict, blank=True)

    originality_declared = models.BooleanField(default=False)

    is_preview = models.BooleanField(
        default=False,
        db_index=True,
    )

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

    submitted_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    approved_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    class Meta:
        app_label = "learning"

        ordering = ["-created_at"]

        constraints = [
            models.UniqueConstraint(
                fields=[
                    "enrollment",
                    "is_preview",
                    "revision_number",
                ],
                name="pro_project_revision_unique",
            ),
            models.UniqueConstraint(
                fields=["enrollment", "is_preview"],
                condition=Q(status__in=[
                    "DRAFT",
                    "SUBMITTED",
                    "UNDER_REVIEW",
                ]),
                name="pro_project_one_active_submission",
            ),
            models.UniqueConstraint(
                fields=["enrollment", "is_preview"],
                condition=Q(status="APPROVED"),
                name="pro_project_one_approved",
            ),
            models.CheckConstraint(
                condition=Q(revision_number__gte=1),
                name="pro_project_positive_revision",
            ),
        ]

    def __str__(self):
        return (
            f"{self.reference} — "
            f"Revision {self.revision_number}"
        )


class ProfessionalProjectAttachment(models.Model):

    class Category(models.TextChoices):
        SOURCE_CODE = "SOURCE_CODE", "Source code"
        DOCUMENTATION = "DOCUMENTATION", "Documentation"
        REPORT = "REPORT", "Project report"
        IMAGE = "IMAGE", "Image evidence"
        VIDEO = "VIDEO", "Video demonstration"
        DESIGN = "DESIGN", "Design file"
        SIMULATION = "SIMULATION", "Simulation file"
        OTHER = "OTHER", "Other evidence"

    reference = models.UUIDField(
        default=uuid.uuid4,
        unique=True,
        editable=False,
    )

    submission = models.ForeignKey(
        ProfessionalProjectSubmission,
        on_delete=models.PROTECT,
        related_name="attachments",
    )

    category = models.CharField(
        max_length=25,
        choices=Category.choices,
    )

    original_name = models.CharField(max_length=255)

    storage_key = models.CharField(
        max_length=500,
        unique=True,
    )

    content_type = models.CharField(max_length=150)

    size_bytes = models.PositiveBigIntegerField()

    sha256 = models.CharField(max_length=64)

    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        app_label = "learning"

        ordering = ["uploaded_at"]

    def __str__(self):
        return self.original_name


class ProfessionalProjectReview(models.Model):

    class Decision(models.TextChoices):
        APPROVED = "APPROVED", "Approved"
        REVISION_REQUIRED = (
            "REVISION_REQUIRED",
            "Revision required",
        )

    submission = models.OneToOneField(
        ProfessionalProjectSubmission,
        on_delete=models.PROTECT,
        related_name="review",
    )

    reviewer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="professional_project_reviews",
    )

    criterion_results = models.JSONField(default=list)

    score = models.DecimalField(
        max_digits=5,
        decimal_places=2,
    )

    decision = models.CharField(
        max_length=25,
        choices=Decision.choices,
    )

    feedback = models.TextField()

    reviewed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        app_label = "learning"

        constraints = [
            models.CheckConstraint(
                condition=Q(score__gte=0, score__lte=100),
                name="pro_project_review_valid_score",
            ),
        ]

    def __str__(self):
        return f"{self.submission.reference} — {self.decision}"
