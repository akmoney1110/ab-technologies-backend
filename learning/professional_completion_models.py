import uuid
from django.conf import settings

from django.db import models

class ProfessionalCompletionPolicy(models.Model):
    course = models.OneToOneField('learning.Course', on_delete=models.PROTECT)
    continuous = models.ManyToManyField('learning.ProfessionalAssessment', related_name='+')
    final = models.ForeignKey('learning.ProfessionalAssessment', on_delete=models.PROTECT, related_name='+')
    continuous_weight = models.PositiveSmallIntegerField(default=40)
    passing_score = models.PositiveSmallIntegerField(default=60)
    final_minimum = models.PositiveSmallIntegerField(default=60)
    is_active = models.BooleanField(default=False)

# FTA_PROFESSIONAL_GRADUATION_RECORD_V1

class ProfessionalCompletionResult(models.Model):

    class Environment(models.TextChoices):
        LEGACY = "LEGACY", "Legacy"
        PREVIEW = "PREVIEW", "Preview"
        OFFICIAL = "OFFICIAL", "Official"

    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        REVOKED = "REVOKED", "Revoked"

    enrollment = models.ForeignKey(
        "learning.Enrollment",
        on_delete=models.PROTECT,
        related_name="professional_completion_results",
    )

    reference = models.UUIDField(
        default=uuid.uuid4,
        unique=True,
        editable=False,
    )

    environment = models.CharField(
        max_length=16,
        choices=Environment.choices,
        default=Environment.LEGACY,
        db_index=True,
    )

    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.ACTIVE,
        db_index=True,
    )

    examination_attempt = models.ForeignKey(
        "learning.ProfessionalAssessmentAttempt",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="graduation_records",
    )

    project_submission = models.ForeignKey(
        "learning.ProfessionalProjectSubmission",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="graduation_records",
    )

    programme_name = models.CharField(
        max_length=255,
        blank=True,
    )

    recipient_name = models.CharField(
        max_length=255,
        blank=True,
    )

    ca_marks = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
    )

    final_marks = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
    )

    score = models.DecimalField(
        max_digits=5,
        decimal_places=2,
    )

    project_score = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
    )

    evidence_schema = models.PositiveSmallIntegerField(
        default=1,
    )

    evidence = models.JSONField()

    academic_snapshot = models.JSONField(
        default=dict,
        blank=True,
    )

    project_snapshot = models.JSONField(
        default=dict,
        blank=True,
    )

    evidence_digest = models.CharField(
        max_length=64,
        blank=True,
        editable=False,
    )

    authorized_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="authorized_professional_graduations",
    )

    authorized_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    graduated_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    revoked_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="revoked_professional_graduations",
    )

    revoked_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    revocation_reason = models.TextField(
        blank=True,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:

        ordering = ["-created_at", "-pk"]

        constraints = [

            models.UniqueConstraint(
                fields=["enrollment", "environment"],
                name="unique_pro_completion_environment",
            ),

            models.CheckConstraint(
                condition=models.Q(
                    environment__in=[
                        "LEGACY",
                        "PREVIEW",
                        "OFFICIAL",
                    ],
                ),
                name="pro_completion_valid_environment",
            ),

            models.CheckConstraint(
                condition=models.Q(
                    status__in=["ACTIVE", "REVOKED"],
                ),
                name="pro_completion_valid_status",
            ),

            models.CheckConstraint(
                condition=models.Q(
                    score__gte=0,
                    score__lte=100,
                ),
                name="pro_completion_score_range",
            ),

            models.CheckConstraint(
                condition=(
                    models.Q(ca_marks__isnull=True)
                    | models.Q(
                        ca_marks__gte=0,
                        ca_marks__lte=40,
                    )
                ),
                name="pro_completion_ca_range",
            ),

            models.CheckConstraint(
                condition=(
                    models.Q(final_marks__isnull=True)
                    | models.Q(
                        final_marks__gte=0,
                        final_marks__lte=60,
                    )
                ),
                name="pro_completion_final_range",
            ),

            models.CheckConstraint(
                condition=(
                    models.Q(project_score__isnull=True)
                    | models.Q(
                        project_score__gte=0,
                        project_score__lte=100,
                    )
                ),
                name="pro_completion_project_range",
            ),

            models.CheckConstraint(
                condition=(
                    models.Q(environment="LEGACY")
                    | (
                        models.Q(
                            examination_attempt__isnull=False,
                            project_submission__isnull=False,
                            ca_marks__isnull=False,
                            final_marks__isnull=False,
                            project_score__isnull=False,
                            authorized_by__isnull=False,
                            authorized_at__isnull=False,
                            graduated_at__isnull=False,
                            score__gte=60,
                        )
                        & ~models.Q(evidence_digest="")
                        & ~models.Q(programme_name="")
                        & ~models.Q(recipient_name="")
                    )
                ),
                name="pro_completion_required_evidence",
            ),

            models.CheckConstraint(
                condition=(
                    models.Q(
                        status="ACTIVE",
                        revoked_by__isnull=True,
                        revoked_at__isnull=True,
                        revocation_reason="",
                    )
                    | (
                        models.Q(
                            status="REVOKED",
                            revoked_by__isnull=False,
                            revoked_at__isnull=False,
                        )
                        & ~models.Q(revocation_reason="")
                    )
                ),
                name="pro_completion_revocation_consistency",
            ),
        ]

    @property
    def is_official(self):

        return self.environment == self.Environment.OFFICIAL

    @property
    def is_preview(self):

        return self.environment == self.Environment.PREVIEW

    def __str__(self):

        return f"{self.reference} — {self.environment}"

