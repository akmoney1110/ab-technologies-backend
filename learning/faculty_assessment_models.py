import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import models


class FacultyAssessment(models.Model):

    TYPES = [
        ("GENERAL", "General Faculty Competency"),
        ("ACADEMIC", "Academic Technical Competency"),
        ("PROFESSIONAL", "Professional Technical Competency"),
    ]

    title = models.CharField(max_length=255)

    assessment_type = models.CharField(
        max_length=20,
        choices=TYPES,
    )

    academic_term = models.ForeignKey(
        "learning.AcademicTerm",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="faculty_assessments",
    )

    professional_course = models.ForeignKey(
        "learning.Course",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="faculty_assessments",
    )

    description = models.TextField(blank=True)

    duration_minutes = models.PositiveIntegerField(
        default=45,
        validators=[
            MinValueValidator(1),
            MaxValueValidator(180),
        ],
    )

    question_count = models.PositiveIntegerField(
        default=50,
        validators=[
            MinValueValidator(1),
            MaxValueValidator(200),
        ],
    )

    reasoning_question_count = models.PositiveIntegerField(
        default=10,
    )

    pass_mark = models.PositiveIntegerField(
        default=80,
        validators=[
            MinValueValidator(1),
            MaxValueValidator(100),
        ],
    )

    is_published = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        app_label = "learning"
        ordering = ["assessment_type", "title"]

    def __str__(self):
        return self.title

    def clean(self):
        super().clean()

        if self.reasoning_question_count > self.question_count:
            raise ValidationError(
                "Reasoning questions cannot exceed total questions."
            )

        if self.assessment_type == "GENERAL":
            if self.academic_term_id or self.professional_course_id:
                raise ValidationError(
                    "General assessments cannot belong to a term or course."
                )

        elif self.assessment_type == "ACADEMIC":
            if not self.academic_term_id or self.professional_course_id:
                raise ValidationError(
                    "Academic assessments require an academic term only."
                )

        elif self.assessment_type == "PROFESSIONAL":
            if not self.professional_course_id or self.academic_term_id:
                raise ValidationError(
                    "Professional assessments require a course only."
                )


class FacultyAssessmentQuestion(models.Model):

    CATEGORIES = [
        ("REASONING", "Logical Reasoning"),
        ("TEACHING", "Teaching Methodology"),
        ("COMMUNICATION", "Communication and Comprehension"),
        ("ETHICS", "Professional Ethics"),
        ("TECHNICAL", "Technical Knowledge"),
        ("PROBLEM_SOLVING", "Applied Problem Solving"),
    ]

    DIFFICULTIES = [
        ("BASIC", "Basic"),
        ("INTERMEDIATE", "Intermediate"),
        ("ADVANCED", "Advanced"),
    ]

    OPTIONS = [
        ("A", "Option A"),
        ("B", "Option B"),
        ("C", "Option C"),
        ("D", "Option D"),
    ]

    assessment = models.ForeignKey(
        FacultyAssessment,
        on_delete=models.PROTECT,
        related_name="questions",
    )

    category = models.CharField(
        max_length=20,
        choices=CATEGORIES,
    )

    difficulty = models.CharField(
        max_length=20,
        choices=DIFFICULTIES,
        default="INTERMEDIATE",
    )

    question = models.TextField()

    option_a = models.TextField()
    option_b = models.TextField()
    option_c = models.TextField()
    option_d = models.TextField()

    correct_option = models.CharField(
        max_length=1,
        choices=OPTIONS,
    )

    explanation = models.TextField(blank=True)

    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        app_label = "learning"
        ordering = ["id"]

    def __str__(self):
        return self.question[:100]

    def clean(self):
        super().clean()

        options = [
            self.option_a,
            self.option_b,
            self.option_c,
            self.option_d,
        ]

        normalized = [
            str(option).strip().casefold()
            for option in options
        ]

        if not all(normalized):
            raise ValidationError(
                "All four answer options are required."
            )

        if len(set(normalized)) != 4:
            raise ValidationError(
                "Answer options must be different."
            )


class FacultyAssessmentAssignment(models.Model):

    STATUSES = [
        ("ASSIGNED", "Assigned"),
        ("IN_PROGRESS", "In Progress"),
        ("PASSED", "Passed"),
        ("FAILED", "Failed"),
        ("CANCELLED", "Cancelled"),
    ]

    application = models.ForeignKey(
        "learning.TeacherApplication",
        on_delete=models.PROTECT,
        related_name="faculty_assessment_assignments",
    )

    assessment = models.ForeignKey(
        FacultyAssessment,
        on_delete=models.PROTECT,
        related_name="assignments",
    )

    assigned_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="assigned_faculty_assessments",
    )

    status = models.CharField(
        max_length=20,
        choices=STATUSES,
        default="ASSIGNED",
    )

    available_from = models.DateTimeField()

    available_until = models.DateTimeField()

    max_attempts = models.PositiveIntegerField(
        default=1,
        validators=[
            MinValueValidator(1),
            MaxValueValidator(10),
        ],
    )

    assigned_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        app_label = "learning"

        constraints = [
            models.UniqueConstraint(
                fields=["application", "assessment"],
                name="fta_unique_faculty_assessment_assignment",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    available_until__gt=models.F("available_from")
                ),
                name="fta_faculty_assignment_valid_window",
            ),
        ]

    def __str__(self):
        return f"{self.application.email} — {self.assessment.title}"

    def clean(self):
        super().clean()

        if (
            self.available_from
            and self.available_until
            and self.available_until <= self.available_from
        ):
            raise ValidationError(
                "Closing time must be after opening time."
            )

        if not self.application_id or not self.assessment_id:
            return

        if not self.application.verified_at:
            raise ValidationError(
                "Applicant must verify their email first."
            )

        if self.application.status not in (
            "SHORTLISTED",
            "ASSESSMENT",
            "QUALIFIED",
            "NOT_QUALIFIED",
        ):
            raise ValidationError(
                "Applicant must be shortlisted for assessment."
            )

        if not self.assessment.is_published:
            raise ValidationError(
                "Only published assessments can be assigned."
            )

        preferences = self.application.teaching_preferences or []

        if self.assessment.assessment_type == "ACADEMIC":
            allowed = any(
                item.get("programme") == "ACADEMIC"
                and item.get("term_id") == self.assessment.academic_term_id
                for item in preferences
            )

            if not allowed:
                raise ValidationError(
                    "This academic term is not among the applicant's preferences."
                )

        elif self.assessment.assessment_type == "PROFESSIONAL":
            allowed = any(
                item.get("programme") == "PROFESSIONAL"
                and item.get("course_id") == self.assessment.professional_course_id
                for item in preferences
            )

            if not allowed:
                raise ValidationError(
                    "This course is not among the applicant's preferences."
                )


class FacultyAssessmentAttempt(models.Model):

    STATUSES = [
        ("IN_PROGRESS", "In Progress"),
        ("SUBMITTED", "Submitted"),
        ("EXPIRED", "Expired"),
    ]

    reference = models.UUIDField(
        default=uuid.uuid4,
        unique=True,
        editable=False,
    )

    assignment = models.ForeignKey(
        FacultyAssessmentAssignment,
        on_delete=models.PROTECT,
        related_name="attempts",
    )

    attempt_number = models.PositiveIntegerField()

    status = models.CharField(
        max_length=20,
        choices=STATUSES,
        default="IN_PROGRESS",
    )

    # Private server-side examination snapshot.
    # Includes randomized questions and answer keys.
    question_snapshot = models.JSONField(default=list)

    # Applicant responses.
    answers = models.JSONField(default=dict, blank=True)

    question_count = models.PositiveIntegerField()

    pass_mark = models.PositiveIntegerField()

    started_at = models.DateTimeField()

    expires_at = models.DateTimeField()

    submitted_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    correct_count = models.PositiveIntegerField(default=0)

    score = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
    )

    passed = models.BooleanField(
        null=True,
        blank=True,
    )

    class Meta:
        app_label = "learning"

        constraints = [
            models.UniqueConstraint(
                fields=["assignment", "attempt_number"],
                name="fta_unique_faculty_attempt_number",
            ),
            models.UniqueConstraint(
                fields=["assignment"],
                condition=models.Q(status="IN_PROGRESS"),
                name="fta_single_active_faculty_attempt",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    expires_at__gt=models.F("started_at")
                ),
                name="fta_faculty_attempt_valid_window",
            ),
        ]

    def __str__(self):
        return (
            f"{self.assignment} — "
            f"Attempt {self.attempt_number}"
        )
