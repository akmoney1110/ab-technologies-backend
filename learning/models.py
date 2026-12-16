from django.db import models
from uuid import uuid4
import uuid
# Create your models here.
from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone
from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone

class TrainingCategory(models.Model):
    name = models.CharField(max_length=150, unique=True)
    slug = models.SlugField(max_length=180, unique=True)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "Training Category"
        verbose_name_plural = "Training Categories"

    def __str__(self):
        return self.name


class Course(models.Model):

    class Difficulty(models.TextChoices):
        BEGINNER = "BEGINNER", "Beginner"
        INTERMEDIATE = "INTERMEDIATE", "Intermediate"
        ADVANCED = "ADVANCED", "Advanced"
        ALL_LEVELS = "ALL_LEVELS", "All Levels"

    class CourseType(models.TextChoices):
        SELF_PACED = "SELF_PACED", "Self Paced"
        LIVE = "LIVE", "Live Training"
        HYBRID = "HYBRID", "Hybrid"

    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        PUBLISHED = "PUBLISHED", "Published"
        ARCHIVED = "ARCHIVED", "Archived"

    category = models.ForeignKey(
        TrainingCategory,
        on_delete=models.PROTECT,
        related_name="courses",
    )

    title = models.CharField(max_length=255)

    slug = models.SlugField(
        max_length=280,
        unique=True,
    )

    short_description = models.CharField(
        max_length=500,
        blank=True,
    )

    description = models.TextField()

    thumbnail = models.ImageField(
        upload_to="learning/courses/",
        blank=True,
        null=True,
    )

    instructor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="courses_taught",
    )

    difficulty = models.CharField(
        max_length=20,
        choices=Difficulty.choices,
        default=Difficulty.ALL_LEVELS,
    )

    course_type = models.CharField(
        max_length=20,
        choices=CourseType.choices,
        default=CourseType.SELF_PACED,
    )

    duration_hours = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        default=0,
    )

    price = models.DecimalField(
        max_digits=15,
        decimal_places=2,
        default=0,
    )

    is_free = models.BooleanField(default=False)

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.DRAFT,
    )

    is_featured = models.BooleanField(default=False)

    enrollment_limit = models.PositiveIntegerField(
        null=True,
        blank=True,
    )

    published_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["status"]),
            models.Index(fields=["category", "status"]),
            models.Index(fields=["is_featured"]),
        ]

    def __str__(self):
        return self.title

    @property
    def is_published(self):
        return self.status == self.Status.PUBLISHED

    @property
    def module_count(self):
        return self.modules.count()

    @property
    def lesson_count(self):
        return Lesson.objects.filter(
            module__course=self
        ).count()


class CourseModule(models.Model):
    course = models.ForeignKey(
        Course,
        on_delete=models.CASCADE,
        related_name="modules",
    )

    title = models.CharField(max_length=255)

    description = models.TextField(blank=True)

    order = models.PositiveIntegerField(default=0)

    is_published = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["order", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["course", "order"],
                name="unique_course_module_order",
            )
        ]

    def __str__(self):
        return f"{self.course.title} - {self.title}"


class Lesson(models.Model):

    class LessonType(models.TextChoices):
        VIDEO = "VIDEO", "Video"
        ARTICLE = "ARTICLE", "Article"
        DOCUMENT = "DOCUMENT", "Document"
        LIVE = "LIVE", "Live Session"
        QUIZ = "QUIZ", "Quiz"

    module = models.ForeignKey(
        CourseModule,
        on_delete=models.CASCADE,
        related_name="lessons",
    )

    title = models.CharField(max_length=255)

    description = models.TextField(blank=True)

    lesson_type = models.CharField(
        max_length=20,
        choices=LessonType.choices,
        default=LessonType.VIDEO,
    )

    video_url = models.URLField(
        blank=True,
    )

    content = models.TextField(
        blank=True,
    )

    resource_file = models.FileField(
        upload_to="learning/resources/",
        blank=True,
        null=True,
    )

    duration_minutes = models.PositiveIntegerField(
        default=0,
    )

    order = models.PositiveIntegerField(default=0)

    is_free_preview = models.BooleanField(
        default=False,
    )

    is_published = models.BooleanField(
        default=True,
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["order", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["module", "order"],
                name="unique_module_lesson_order",
            )
        ]

    def __str__(self):
        return self.title


class Enrollment(models.Model):

    class Status(models.TextChoices):
        ENROLLED = "ENROLLED", "Enrolled"
        IN_PROGRESS = "IN_PROGRESS", "In Progress"
        COMPLETED = "COMPLETED", "Completed"
        CANCELLED = "CANCELLED", "Cancelled"
        SUSPENDED = "SUSPENDED", "Suspended"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="course_enrollments",
    )

    course = models.ForeignKey(
        Course,
        on_delete=models.CASCADE,
        related_name="enrollments",
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.ENROLLED,
    )

    enrolled_at = models.DateTimeField(
        auto_now_add=True,
    )

    started_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    completed_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    expires_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    progress_percentage = models.PositiveIntegerField(
        default=0,
        validators=[
            MinValueValidator(0),
            MaxValueValidator(100),
        ],
    )

    class Meta:
        ordering = ["-enrolled_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "course"],
                name="unique_user_course_enrollment",
            )
        ]
        indexes = [
            models.Index(fields=["user", "status"]),
            models.Index(fields=["course", "status"]),
        ]

    def __str__(self):
        return f"{self.user} - {self.course}"

    def mark_started(self):
        if not self.started_at:
            self.started_at = timezone.now()

        if self.status == self.Status.ENROLLED:
            self.status = self.Status.IN_PROGRESS

        self.save(
            update_fields=[
                "started_at",
                "status",
            ]
        )

    def mark_completed(self):
        self.status = self.Status.COMPLETED
        self.progress_percentage = 100
        self.completed_at = timezone.now()

        self.save(
            update_fields=[
                "status",
                "progress_percentage",
                "completed_at",
            ]
        )


class LessonProgress(models.Model):

    enrollment = models.ForeignKey(
        Enrollment,
        on_delete=models.CASCADE,
        related_name="lesson_progress",
    )

    lesson = models.ForeignKey(
        Lesson,
        on_delete=models.CASCADE,
        related_name="student_progress",
    )

    completed = models.BooleanField(default=False)

    progress_percentage = models.PositiveIntegerField(
        default=0,
        validators=[
            MinValueValidator(0),
            MaxValueValidator(100),
        ],
    )

    last_position_seconds = models.PositiveIntegerField(
        default=0,
    )

    started_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    completed_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["lesson__module__order", "lesson__order"]
        constraints = [
            models.UniqueConstraint(
                fields=["enrollment", "lesson"],
                name="unique_enrollment_lesson_progress",
            )
        ]

    def __str__(self):
        return f"{self.enrollment} - {self.lesson}"


class Quiz(models.Model):
    lesson = models.OneToOneField(
        Lesson,
        on_delete=models.CASCADE,
        related_name="quiz",
    )

    title = models.CharField(max_length=255)

    description = models.TextField(blank=True)

    passing_score = models.PositiveIntegerField(
        default=70,
        validators=[
            MinValueValidator(1),
            MaxValueValidator(100),
        ],
    )

    max_attempts = models.PositiveIntegerField(
        null=True,
        blank=True,
    )

    time_limit_minutes = models.PositiveIntegerField(
        null=True,
        blank=True,
    )

    is_published = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.title


    # Professional assessment configuration
    questions_per_attempt = models.PositiveIntegerField(default=10)
    total_marks = models.PositiveIntegerField(default=10)
    shuffle_questions = models.BooleanField(default=True)
    shuffle_options = models.BooleanField(default=True)



class Question(models.Model):

    class QuestionType(models.TextChoices):
        SINGLE = "SINGLE", "Single Choice"
        MULTIPLE = "MULTIPLE", "Multiple Choice"
        TRUE_FALSE = "TRUE_FALSE", "True / False"

    quiz = models.ForeignKey(
        Quiz,
        on_delete=models.CASCADE,
        related_name="questions",
    )

    question = models.TextField()

    question_type = models.CharField(
        max_length=20,
        choices=QuestionType.choices,
        default=QuestionType.SINGLE,
    )

    order = models.PositiveIntegerField(default=0)

    points = models.PositiveIntegerField(default=1)

    explanation = models.TextField(blank=True)

    class Meta:
        ordering = ["order", "id"]

    def __str__(self):
        return self.question[:100]


class QuestionOption(models.Model):
    question = models.ForeignKey(
        Question,
        on_delete=models.CASCADE,
        related_name="options",
    )

    text = models.CharField(max_length=500)

    is_correct = models.BooleanField(default=False)

    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["order", "id"]

    def __str__(self):
        return self.text


class QuizAttempt(models.Model):

    class Status(models.TextChoices):
        IN_PROGRESS = "IN_PROGRESS", "In Progress"
        PASSED = "PASSED", "Passed"
        FAILED = "FAILED", "Failed"

    enrollment = models.ForeignKey(
        Enrollment,
        on_delete=models.CASCADE,
        related_name="quiz_attempts",
    )

    quiz = models.ForeignKey(
        Quiz,
        on_delete=models.CASCADE,
        related_name="attempts",
    )

    attempt_number = models.PositiveIntegerField(
        default=1,
    )

    score = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        default=0,
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.IN_PROGRESS,
    )

    started_at = models.DateTimeField(
        auto_now_add=True,
    )

    completed_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    class Meta:
        ordering = ["-started_at"]
        constraints = [
            models.UniqueConstraint(
                fields=[
                    "enrollment",
                    "quiz",
                    "attempt_number",
                ],
                name="unique_quiz_attempt_number",
            )
        ]

    def __str__(self):
        return (
            f"{self.enrollment.user} - "
            f"{self.quiz.title} - "
            f"Attempt {self.attempt_number}"
        )


    # Frozen server-side assessment configuration
    snapshot = models.JSONField(default=dict, blank=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    marks_awarded = models.DecimalField(
        max_digits=10, decimal_places=2, default=0
    )
    total_marks = models.DecimalField(
        max_digits=10, decimal_places=2, default=0
    )

    academic_environment = models.CharField(
        max_length=16,
        choices=[
            ("UNCLASSIFIED", "Unclassified"),
            ("PREVIEW", "Development preview"),
            ("OFFICIAL", "Official academic attempt"),
        ],
        default="UNCLASSIFIED",
        db_index=True,
    )




class QuizAnswer(models.Model):
    attempt = models.ForeignKey(
        QuizAttempt,
        on_delete=models.CASCADE,
        related_name="answers",
    )

    question = models.ForeignKey(
        Question,
        on_delete=models.CASCADE,
        related_name="quiz_answers",
    )

    selected_option = models.ForeignKey(
        QuestionOption,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="selected_answers",
    )

    answer_text = models.TextField(
        blank=True,
    )

    is_correct = models.BooleanField(
        default=False,
    )

    points_awarded = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        default=0,
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["attempt", "question"],
                name="unique_attempt_question_answer",
            )
        ]


    # Supports multiple-choice responses
    selected_option_ids = models.JSONField(
        default=list, blank=True
    )



class LiveSession(models.Model):
    course = models.ForeignKey(
        Course,
        on_delete=models.CASCADE,
        related_name="live_sessions",
    )

    title = models.CharField(max_length=255)

    description = models.TextField(blank=True)

    meeting_url = models.URLField()

    scheduled_start = models.DateTimeField()

    scheduled_end = models.DateTimeField()

    recording_url = models.URLField(
        blank=True,
    )

    is_recorded = models.BooleanField(
        default=False,
    )

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.title


class Certificate(models.Model):
    enrollment = models.OneToOneField(
        Enrollment,
        on_delete=models.CASCADE,
        related_name="certificate",
    )

    certificate_number = models.CharField(
        max_length=100,
        unique=True,
    )

    issued_at = models.DateTimeField(
        default=timezone.now,
    )

    certificate_file = models.FileField(
        upload_to="learning/certificates/",
        blank=True,
        null=True,
    )

    verification_code = models.CharField(
        max_length=100,
        unique=True,
    )

    is_valid = models.BooleanField(
        default=True,
    )

    class Meta:
        ordering = ["-issued_at"]

    def __str__(self):
        return self.certificate_number


class CorporateTrainingRequest(models.Model):

    class Status(models.TextChoices):
        REQUESTED = "REQUESTED", "Requested"
        REVIEWING = "REVIEWING", "Reviewing"
        QUOTED = "QUOTED", "Quoted"
        APPROVED = "APPROVED", "Approved"
        SCHEDULED = "SCHEDULED", "Scheduled"
        COMPLETED = "COMPLETED", "Completed"
        CANCELLED = "CANCELLED", "Cancelled"

    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.CASCADE,
        related_name="training_requests",
        null=True,
        blank=True,
    )

    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="corporate_training_requests",
    )

    course = models.ForeignKey(
        Course,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="corporate_training_requests",
    )

    title = models.CharField(max_length=255)

    description = models.TextField(
        blank=True,
    )

    number_of_participants = models.PositiveIntegerField(
        default=1,
    )

    preferred_start_date = models.DateField(
        null=True,
        blank=True,
    )

    preferred_end_date = models.DateField(
        null=True,
        blank=True,
    )

    budget = models.DecimalField(
        max_digits=15,
        decimal_places=2,
        null=True,
        blank=True,
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.REQUESTED,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    def __str__(self):
        return self.title




# ============================================================
# AB TECH BRIDGE EDUCATION PLATFORM
# SCHOOL STRUCTURE
# ============================================================

class SchoolProfile(models.Model):
    organization = models.OneToOneField(
        "organizations.Organization",
        on_delete=models.CASCADE,
        related_name="school_profile",
    )
    is_abtechbridge_school = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.organization.name


class SchoolMembership(models.Model):

    class Role(models.TextChoices):
        SCHOOL_ADMIN = "SCHOOL_ADMIN", "School Admin"
        PRINCIPAL = "PRINCIPAL", "Principal"
        TEACHER = "TEACHER", "Teacher"
        STUDENT = "STUDENT", "Student"

    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.CASCADE,
        related_name="school_memberships",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="school_memberships",
    )
    role = models.CharField(max_length=20, choices=Role.choices)
    is_active = models.BooleanField(default=True)
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "user"],
                name="unique_school_membership",
            )
        ]

    def __str__(self):
        return f"{self.user} - {self.organization} ({self.role})"



# ============================================================
# ACADEMIC STRUCTURE
# Programme -> Form/Level -> Curriculum -> Term
# -> Subject -> Module -> Lesson
# ============================================================

class AcademicProgramme(models.Model):

    class ProgrammeType(models.TextChoices):
        FOUNDATION = "FOUNDATION", "Foundation School"
        TECHNOLOGY = "TECHNOLOGY", "Technology School"
        PROFESSIONAL = "PROFESSIONAL", "Professional School"

    school = models.ForeignKey(
        SchoolProfile,
        on_delete=models.CASCADE,
        related_name="programmes",
        null=True,
        blank=True,
    )
    name = models.CharField(max_length=200)
    programme_type = models.CharField(
        max_length=20,
        choices=ProgrammeType.choices,
    )
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name
class CurriculumVersion(models.Model):
    programme = models.ForeignKey(
        AcademicProgramme,
        on_delete=models.CASCADE,
        related_name="curriculum_versions",
    )
    version = models.CharField(max_length=50)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["programme", "version"],
                name="unique_curriculum_version",
            )
        ]

    def __str__(self):
        return f"{self.programme.name} - {self.version}"

class AcademicLevel(models.Model):
    programme = models.ForeignKey(
        AcademicProgramme,
        on_delete=models.CASCADE,
        related_name="levels",
    )
    name = models.CharField(max_length=150)
    code = models.CharField(max_length=50)
    order = models.PositiveIntegerField(default=1)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["order"]
        constraints = [
            models.UniqueConstraint(
                fields=["programme", "code"],
                name="unique_academic_level_code",
            )
        ]

    def __str__(self):
        return f"{self.programme.name} - {self.name}"

class AcademicYear(models.Model):

    class Status(models.TextChoices):
        UPCOMING = "UPCOMING", "Upcoming"
        ACTIVE = "ACTIVE", "Active"
        COMPLETED = "COMPLETED", "Completed"

    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.CASCADE,
        related_name="academic_years",
    )

    name = models.CharField(max_length=50)

    start_date = models.DateField()

    end_date = models.DateField()

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.UPCOMING,
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-start_date"]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "name"],
                name="unique_school_academic_year",
            )
        ]

    def __str__(self):
        return f"{self.organization} - {self.name}"


class AcademicClass(models.Model):

    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.CASCADE,
        related_name="academic_classes",
    )

    academic_year = models.ForeignKey(
        AcademicYear,
        on_delete=models.CASCADE,
        related_name="classes",
    )

    level = models.ForeignKey(
        AcademicLevel,
        on_delete=models.PROTECT,
        related_name="classes",
    )

    curriculum = models.ForeignKey(
        CurriculumVersion,
        on_delete=models.PROTECT,
        related_name="classes",
    )

    name = models.CharField(max_length=100)

    class_teacher = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="managed_academic_classes",
    )

    capacity = models.PositiveIntegerField(
        null=True,
        blank=True,
    )

    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["level__order", "name"]
        constraints = [
            models.UniqueConstraint(
                fields=[
                    "organization",
                    "academic_year",
                    "level",
                    "name",
                ],
                name="unique_academic_class",
            )
        ]

    def __str__(self):
        return f"{self.level.name} - {self.name}"  


class AcademicTerm(models.Model):
    curriculum = models.ForeignKey(
        CurriculumVersion,
        on_delete=models.CASCADE,
        related_name="terms",
    )
    level = models.ForeignKey(
        AcademicLevel,
        on_delete=models.CASCADE,
        related_name="terms",
    )
    name = models.CharField(max_length=100)
    term_number = models.PositiveSmallIntegerField(
        validators=[
            MinValueValidator(1),
            MaxValueValidator(3),
        ]
    )
    description = models.TextField(blank=True)

    class Meta:
        ordering = ["term_number"]
        constraints = [
            models.UniqueConstraint(
                fields=["curriculum", "level", "term_number"],
                name="unique_academic_term",
            )
        ]

    def __str__(self):
        return f"{self.level.name} - {self.name}"


class AcademicSubject(models.Model):
    term = models.ForeignKey(
        AcademicTerm,
        on_delete=models.CASCADE,
        related_name="subjects",
    )
    name = models.CharField(max_length=200)
    code = models.CharField(max_length=50, blank=True)
    description = models.TextField(blank=True)
    order = models.PositiveIntegerField(default=1)
    is_required = models.BooleanField(default=True)

    class Meta:
        ordering = ["order"]

    def __str__(self):
        return self.name


class AcademicModule(models.Model):
    subject = models.ForeignKey(
        AcademicSubject,
        on_delete=models.CASCADE,
        related_name="modules",
    )
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    order = models.PositiveIntegerField(default=1)
    is_published = models.BooleanField(default=False)

    class Meta:
        ordering = ["order"]

    def __str__(self):
        return self.title


class AcademicLesson(models.Model):

    class LessonType(models.TextChoices):
        VIDEO = "VIDEO", "Video"
        ARTICLE = "ARTICLE", "Article"
        DOCUMENT = "DOCUMENT", "Document"
        PRACTICAL = "PRACTICAL", "Practical"
        LIVE = "LIVE", "Live Lesson"

    module = models.ForeignKey(
        AcademicModule,
        on_delete=models.CASCADE,
        related_name="lessons",
    )

    title = models.CharField(max_length=255)

    lesson_type = models.CharField(
        max_length=20,
        choices=LessonType.choices,
        default=LessonType.ARTICLE,
    )

    description = models.TextField(blank=True)

    content = models.TextField(blank=True)

    video_url = models.URLField(blank=True)

    resource_file = models.FileField(
        upload_to="learning/academic/resources/",
        blank=True,
        null=True,
    )

    duration_minutes = models.PositiveIntegerField(default=0)

    order = models.PositiveIntegerField(default=1)

    is_published = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["order", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["module", "order"],
                name="unique_academic_lesson_order",
            )
        ]

    def __str__(self):
        return self.title
# ============================================================
# ACADEMIC ENROLMENT
# ============================================================

class AcademicEnrollment(models.Model):

    class LearningMode(models.TextChoices):
        SELF_PACED = "SELF_PACED", "Self-Paced Learning"
        LIVE_TEACHER = "LIVE_TEACHER", "Live Teacher Learning"

    class Status(models.TextChoices):
        ENROLLED = "ENROLLED", "Enrolled"
        IN_PROGRESS = "IN_PROGRESS", "In Progress"
        COMPLETED = "COMPLETED", "Completed"
        SUSPENDED = "SUSPENDED", "Suspended"

    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.CASCADE,
        related_name="academic_enrollments",
    )

    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="academic_enrollments",
    )

    level = models.ForeignKey(
        AcademicLevel,
        on_delete=models.PROTECT,
        related_name="enrollments",
    )

    curriculum = models.ForeignKey(
        CurriculumVersion,
        on_delete=models.PROTECT,
        related_name="enrollments",
    )

    academic_year = models.ForeignKey(
        AcademicYear,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="enrollments",
    )

    academic_class = models.ForeignKey(
        AcademicClass,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="students",
    )

    learning_mode = models.CharField(
        max_length=20,
        choices=LearningMode.choices,
        default=LearningMode.SELF_PACED,
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.ENROLLED,
    )

    progress_percentage = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=0,
        validators=[
            MinValueValidator(0),
            MaxValueValidator(100),
        ],
    )

    total_lessons = models.PositiveIntegerField(default=0)
    completed_lessons = models.PositiveIntegerField(default=0)
    total_learning_minutes = models.PositiveIntegerField(default=0)

    last_activity_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    enrolled_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=[
                    "organization",
                    "student",
                    "level",
                    "curriculum",
                    "academic_year",
                ],
                name="unique_academic_enrollment",
            )
        ]

    def __str__(self):
        return f"{self.student} - {self.level}"
    

class AcademicFormCycle(models.Model):
    class Status(models.TextChoices):
        ACTIVE = 'ACTIVE', 'Active'
        FAILED = 'FAILED', 'Failed'
        PASSED = 'PASSED', 'Passed'

    enrollment = models.ForeignKey(
        'AcademicEnrollment', on_delete=models.PROTECT, related_name='form_cycles'
    )
    number = models.PositiveIntegerField()
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.ACTIVE)
    is_current = models.BooleanField(default=True)
    started_at = models.DateTimeField(default=timezone.now)
    ended_at = models.DateTimeField(null=True, blank=True)
    final_score = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    final_exam_attempt = models.ForeignKey(
        'AcademicAssessmentAttempt', on_delete=models.PROTECT,
        null=True, blank=True, related_name='completed_form_cycles',
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['enrollment', 'number'], name='unique_form_cycle_number'),
            models.UniqueConstraint(
                fields=['enrollment'], condition=models.Q(is_current=True),
                name='unique_current_form_cycle',
            ),
        ]

class AcademicAttendanceSession(models.Model):

    academic_class = models.ForeignKey(
        AcademicClass,
        on_delete=models.CASCADE,
        related_name="attendance_sessions",
    )

    subject = models.ForeignKey(
        AcademicSubject,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="attendance_sessions",
    )

    date = models.DateField(default=timezone.localdate)

    topic = models.CharField(max_length=255, blank=True)

    marked_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="marked_attendance_sessions",
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-date"]
        constraints = [
            models.UniqueConstraint(
                fields=["academic_class", "subject", "date"],
                name="unique_class_subject_attendance_date",
            )
        ]

    def __str__(self):
        return f"{self.academic_class} - {self.date}"
    

class AcademicAttendanceRecord(models.Model):

    class Status(models.TextChoices):
        PRESENT = "PRESENT", "Present"
        ABSENT = "ABSENT", "Absent"
        LATE = "LATE", "Late"
        EXCUSED = "EXCUSED", "Excused"

    session = models.ForeignKey(
        AcademicAttendanceSession,
        on_delete=models.CASCADE,
        related_name="records",
    )

    enrollment = models.ForeignKey(
        AcademicEnrollment,
        on_delete=models.CASCADE,
        related_name="attendance_records",
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PRESENT,
    )

    remarks = models.TextField(blank=True)

    recorded_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["session", "enrollment"],
                name="unique_student_attendance_record",
            )
        ]

    def __str__(self):
        return f"{self.enrollment.student} - {self.status}"



class AcademicReportCard(models.Model):

    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        PUBLISHED = "PUBLISHED", "Published"

    enrollment = models.ForeignKey(
        AcademicEnrollment,
        on_delete=models.CASCADE,
        related_name="report_cards",
    )

    term = models.ForeignKey(
        AcademicTerm,
        on_delete=models.PROTECT,
        related_name="report_cards",
    )

    total_marks = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0,
    )
    grading_scale = models.ForeignKey(
    "AcademicGradingScale",
    on_delete=models.PROTECT,
    null=True,
    blank=True,
    related_name="report_cards",
    )

    average_score = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        default=0,
    )

    position = models.PositiveIntegerField(
        null=True,
        blank=True,
    )

    teacher_comment = models.TextField(blank=True)

    principal_comment = models.TextField(blank=True)

    attendance_percentage = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=0,
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.DRAFT,
    )

    published_at = models.DateTimeField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["enrollment", "term"],
                name="unique_student_term_report",
            )
        ]

    def __str__(self):
        return f"{self.enrollment.student} - {self.term}"            
# ============================================================
# VIRTUAL PRACTICE LAB
# ============================================================
def generate_academy_live_room_name():
    return f"ab-academy-{uuid.uuid4().hex}"


class AcademicProgression(models.Model):

    class Decision(models.TextChoices):
        PROMOTED = "PROMOTED", "Promoted"
        REPEATED = "REPEATED", "Repeat Level"
        COMPLETED = "COMPLETED", "Programme Completed"
        WITHDRAWN = "WITHDRAWN", "Withdrawn"

    from_enrollment = models.OneToOneField(
        AcademicEnrollment,
        on_delete=models.PROTECT,
        related_name="progression",
    )

    to_enrollment = models.ForeignKey(
        AcademicEnrollment,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="previous_progressions",
    )

    decision = models.CharField(
        max_length=20,
        choices=Decision.choices,
    )

    previous_average = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        null=True,
        blank=True,
    )

    remarks = models.TextField(blank=True)

    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="approved_academic_progressions",
    )

    decision_date = models.DateTimeField(default=timezone.now)

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return (
            f"{self.from_enrollment.student} - "
            f"{self.get_decision_display()}"
        )
    


class AcademicLiveSession(models.Model):

    class Status(models.TextChoices):
        SCHEDULED = "SCHEDULED", "Scheduled"
        LIVE = "LIVE", "Live"
        COMPLETED = "COMPLETED", "Completed"
        CANCELLED = "CANCELLED", "Cancelled"

    class Provider(models.TextChoices):
        LIVEKIT = "LIVEKIT", "LiveKit"
        EXTERNAL = "EXTERNAL", "External Meeting"

    class RecordingStatus(models.TextChoices):
        NOT_STARTED = "NOT_STARTED", "Not Started"
        STARTING = "STARTING", "Starting"
        RECORDING = "RECORDING", "Recording"
        PROCESSING = "PROCESSING", "Processing"
        READY = "READY", "Ready"
        FAILED = "FAILED", "Failed"
    level = models.ForeignKey(
    AcademicLevel,
    on_delete=models.PROTECT,
    related_name="live_sessions",
)    

    academic_class = models.ForeignKey(
        AcademicClass,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="live_sessions",
    )

    subject = models.ForeignKey(
        AcademicSubject,
        on_delete=models.CASCADE,
        related_name="live_sessions",
    )

    lesson = models.ForeignKey(
        AcademicLesson,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="live_sessions",
    )

    teacher = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="academic_live_sessions",
    )

    title = models.CharField(max_length=255)
    description = models.TextField(blank=True)

    # External meeting link, if the session uses an external provider.
    # LiveKit sessions use the secure token-generation endpoint instead.
    meeting_url = models.URLField(blank=True)

    provider = models.CharField(
        max_length=20,
        choices=Provider.choices,
        default=Provider.LIVEKIT,
    )

    # Unique room identifier used by the LiveKit server.
    room_name = models.CharField(
    max_length=150,
    unique=True,
    default=generate_academy_live_room_name,
)

    # Optional LiveKit room SID returned by the server.
    room_sid = models.CharField(
        max_length=150,
        blank=True,
    )

    scheduled_start = models.DateTimeField()
    scheduled_end = models.DateTimeField()

    actual_started_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    actual_ended_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.SCHEDULED,
    )

    # Classroom access and participation controls.
    max_participants = models.PositiveIntegerField(default=100)

    allow_student_microphone = models.BooleanField(default=True)
    allow_student_camera = models.BooleanField(default=True)
    allow_student_screen_share = models.BooleanField(default=False)

    chat_enabled = models.BooleanField(default=True)
    student_chat_enabled = models.BooleanField(default=True)

    # Recording controls.
    recording_enabled = models.BooleanField(default=False)

    recording_status = models.CharField(
        max_length=20,
        choices=RecordingStatus.choices,
        default=RecordingStatus.NOT_STARTED,
    )

    # Retained for compatibility with your previous model.
    recording_url = models.URLField(blank=True)
    is_recorded = models.BooleanField(default=False)

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_academic_live_sessions",
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["scheduled_start"]
        indexes = [
            models.Index(fields=["academic_class", "status"]),
            models.Index(fields=["teacher", "scheduled_start"]),
            models.Index(fields=["status", "scheduled_start"]),
            models.Index(fields=["subject", "scheduled_start"]),
        ]

    def __str__(self):
        return self.title

    def save(self, *args, **kwargs):
        if not self.room_name:
            self.room_name = f"ab-academy-{uuid.uuid4().hex}"

        super().save(*args, **kwargs)

    def clean(self):
        super().clean()

        if self.scheduled_start and self.scheduled_end:
            if self.scheduled_end <= self.scheduled_start:
                raise ValidationError(
                "Session end time must be after start time."
            )

        if self.subject_id and self.level_id:
            if self.subject.term.level_id != self.level_id:
                raise ValidationError({
                "subject": "This subject does not belong to the selected level."
                })

        if self.lesson_id and self.subject_id:
            if self.lesson.module.subject_id != self.subject_id:
                raise ValidationError({
                "lesson": "This lesson does not belong to the selected subject."
            })

        if self.status == self.Status.COMPLETED and not self.actual_ended_at:
            raise ValidationError(
            "Completed sessions must have an actual end time."
        )



class AcademicLiveParticipant(models.Model):

    class Role(models.TextChoices):
        TEACHER = "TEACHER", "Teacher"
        STUDENT = "STUDENT", "Student"
        MODERATOR = "MODERATOR", "Moderator"

    class AttendanceStatus(models.TextChoices):
        JOINED = "JOINED", "Joined"
        LEFT = "LEFT", "Left"
        REMOVED = "REMOVED", "Removed"

    session = models.ForeignKey(
        AcademicLiveSession,
        on_delete=models.CASCADE,
        related_name="participants",
    )

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="academic_live_participations",
    )

    enrollment = models.ForeignKey(
        AcademicEnrollment,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="live_participations",
    )

    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.STUDENT,
    )

    attendance_status = models.CharField(
        max_length=20,
        choices=AttendanceStatus.choices,
        default=AttendanceStatus.JOINED,
    )

    livekit_identity = models.CharField(
        max_length=150,
        blank=True,
    )

    joined_at = models.DateTimeField(default=timezone.now)
    left_at = models.DateTimeField(null=True, blank=True)

    duration_seconds = models.PositiveIntegerField(default=0)

    is_muted = models.BooleanField(default=False)
    camera_enabled = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["joined_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["session", "user"],
                name="unique_live_session_participant",
            )
        ]
        indexes = [
            models.Index(fields=["session", "role"]),
            models.Index(fields=["user", "joined_at"]),
        ]

    def __str__(self):
        return f"{self.user} - {self.session.title}"

    def mark_left(self):
        if self.left_at:
            return

        now = timezone.now()

        self.left_at = now
        self.attendance_status = self.AttendanceStatus.LEFT
        self.duration_seconds = max(
            0,
            int((now - self.joined_at).total_seconds()),
        )

        self.save(update_fields=[
            "left_at",
            "attendance_status",
            "duration_seconds",
            "updated_at",
        ])





class AcademicLiveChatMessage(models.Model):

    class MessageType(models.TextChoices):
        TEXT = "TEXT", "Text"
        SYSTEM = "SYSTEM", "System Message"
        ANNOUNCEMENT = "ANNOUNCEMENT", "Announcement"

    session = models.ForeignKey(
        AcademicLiveSession,
        on_delete=models.CASCADE,
        related_name="chat_messages",
    )

    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="academic_live_messages",
    )

    message_type = models.CharField(
        max_length=20,
        choices=MessageType.choices,
        default=MessageType.TEXT,
    )

    message = models.TextField(max_length=5000)

    reply_to = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="replies",
    )

    is_pinned = models.BooleanField(default=False)
    is_deleted = models.BooleanField(default=False)

    edited_at = models.DateTimeField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]
        indexes = [
            models.Index(fields=["session", "created_at"]),
            models.Index(fields=["sender", "created_at"]),
        ]

    def __str__(self):
        return f"Message in {self.session.title}"
    


class AcademicLiveRecording(models.Model):

    class Status(models.TextChoices):
        REQUESTED = "REQUESTED", "Requested"
        STARTING = "STARTING", "Starting"
        RECORDING = "RECORDING", "Recording"
        PROCESSING = "PROCESSING", "Processing"
        READY = "READY", "Ready"
        FAILED = "FAILED", "Failed"

    session = models.ForeignKey(
        AcademicLiveSession,
        on_delete=models.CASCADE,
        related_name="recordings",
    )

    # LiveKit Egress identifier.
    egress_id = models.CharField(
        max_length=150,
        blank=True,
        db_index=True,
    )

    file = models.FileField(
        upload_to="academic/live_recordings/",
        null=True,
        blank=True,
    )

    recording_url = models.URLField(blank=True)

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.REQUESTED,
    )

    started_at = models.DateTimeField(null=True, blank=True)
    ended_at = models.DateTimeField(null=True, blank=True)

    duration_seconds = models.PositiveIntegerField(default=0)

    file_size_bytes = models.PositiveBigIntegerField(
        null=True,
        blank=True,
    )

    error_message = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["session", "status"]),
        ]

    def __str__(self):
        return f"Recording - {self.session.title}"





class AcademicLiveSessionEvent(models.Model):

    class EventType(models.TextChoices):
        SESSION_STARTED = "SESSION_STARTED", "Session Started"
        SESSION_ENDED = "SESSION_ENDED", "Session Ended"
        PARTICIPANT_JOINED = "PARTICIPANT_JOINED", "Participant Joined"
        PARTICIPANT_LEFT = "PARTICIPANT_LEFT", "Participant Left"
        PARTICIPANT_REMOVED = "PARTICIPANT_REMOVED", "Participant Removed"
        RECORDING_STARTED = "RECORDING_STARTED", "Recording Started"
        RECORDING_STOPPED = "RECORDING_STOPPED", "Recording Stopped"
        RECORDING_FAILED = "RECORDING_FAILED", "Recording Failed"
        PERMISSIONS_CHANGED = "PERMISSIONS_CHANGED", "Permissions Changed"

    session = models.ForeignKey(
        AcademicLiveSession,
        on_delete=models.CASCADE,
        related_name="events",
    )

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="academic_live_session_events",
    )

    event_type = models.CharField(
        max_length=30,
        choices=EventType.choices,
    )

    description = models.TextField(blank=True)

    metadata = models.JSONField(default=dict, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]
        indexes = [
            models.Index(fields=["session", "event_type"]),
            models.Index(fields=["session", "created_at"]),
        ]

    def __str__(self):
        return f"{self.session.title} - {self.get_event_type_display()}"



class AcademicLessonObjective(models.Model):

    lesson = models.ForeignKey(
        AcademicLesson,
        on_delete=models.CASCADE,
        related_name="objectives",
    )

    title = models.CharField(max_length=255)

    description = models.TextField(blank=True)

    order = models.PositiveIntegerField(default=1)

    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["order", "id"]

    def __str__(self):
        return f"{self.lesson.title} - {self.title}"










class AcademicLessonSection(models.Model):

    class SectionType(models.TextChoices):
        TEXT = "TEXT", "Text"
        IMAGE = "IMAGE", "Image"
        VIDEO = "VIDEO", "Video"
        CODE = "CODE", "Code Example"
        EMBED = "EMBED", "Embedded Content"
        CALLOUT = "CALLOUT", "Important Note"
        FILE = "FILE", "File"
        ANIMATION = "ANIMATION", "Educational Animation"
        INTERACTIVE = "INTERACTIVE", "Interactive Demonstration"
        MODEL_3D = "MODEL_3D", "Interactive 3D Model"
        COMPARISON = "COMPARISON", "Visual Comparison"
        EXAMPLE = "EXAMPLE", "Worked Example"
        KNOWLEDGE_CHECK = "KNOWLEDGE_CHECK", "Knowledge Check"
        SUMMARY = "SUMMARY", "Lesson Summary"

    lesson = models.ForeignKey(
        AcademicLesson,
        on_delete=models.CASCADE,
        related_name="sections",
    )

    title = models.CharField(max_length=255, blank=True)

    section_type = models.CharField(
        max_length=20,
        choices=SectionType.choices,
        default=SectionType.TEXT,
    )

    content = models.TextField(blank=True)

    # Additional display configuration, e.g. language for code,
    # image caption, or embed presentation options.
    configuration = models.JSONField(default=dict, blank=True)

    file = models.FileField(
        upload_to="academic/lesson_sections/",
        null=True,
        blank=True,
    )

    external_url = models.URLField(blank=True)

    order = models.PositiveIntegerField(default=1)

    is_published = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["order", "id"]

    def __str__(self):
        return f"{self.lesson.title} - {self.title or self.get_section_type_display()}"
    def clean(self):
        super().clean()

        from learning.services.teaching_validation import (
        validate_teaching_configuration,
    )

        validate_teaching_configuration(
        self.section_type,
        self.configuration,
    )


class AcademicLessonDiscussion(models.Model):

    class Status(models.TextChoices):
        OPEN = "OPEN", "Open"
        RESOLVED = "RESOLVED", "Resolved"
        CLOSED = "CLOSED", "Closed"

    lesson = models.ForeignKey(
        AcademicLesson,
        on_delete=models.CASCADE,
        related_name="discussions",
    )

    enrollment = models.ForeignKey(
        AcademicEnrollment,
        on_delete=models.CASCADE,
        related_name="lesson_discussions",
    )

    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="academic_lesson_discussions",
    )

    title = models.CharField(max_length=255)

    message = models.TextField()

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.OPEN,
    )

    is_pinned = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-is_pinned", "-created_at"]
        indexes = [
            models.Index(fields=["lesson", "status"]),
            models.Index(fields=["enrollment", "created_at"]),
        ]

    def __str__(self):
        return self.title


class AcademicLessonDiscussionReply(models.Model):

    discussion = models.ForeignKey(
        AcademicLessonDiscussion,
        on_delete=models.CASCADE,
        related_name="replies",
    )

    parent = models.ForeignKey(
        "self",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="child_replies",
    )

    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="academic_lesson_discussion_replies",
    )

    message = models.TextField()
    is_teacher_response = models.BooleanField(default=False)
    is_edited = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return f"Reply to {self.discussion.title}"







class AcademicCertificate(models.Model):

    enrollment = models.OneToOneField(
        AcademicEnrollment,
        on_delete=models.CASCADE,
        related_name="certificate",
    )

    certificate_number = models.CharField(
        max_length=100,
        unique=True,
    )

    verification_code = models.CharField(
        max_length=100,
        unique=True,
    )

    issued_at = models.DateTimeField(default=timezone.now)

    certificate_file = models.FileField(
        upload_to="learning/academic/certificates/",
        blank=True,
        null=True,
    )

    is_valid = models.BooleanField(default=True)

    issued_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="issued_academic_certificates",
    )

    def __str__(self):
        return self.certificate_number











class LabEnvironment(models.Model):

    class EnvironmentType(models.TextChoices):
        VIRTUAL_DESKTOP = "VIRTUAL_DESKTOP", "Virtual Desktop"
        HARDWARE = "HARDWARE", "Hardware Simulation"
        BROWSER = "BROWSER", "Browser Simulation"
        CODE_EDITOR = "CODE_EDITOR", "Code Editor"
        PYTHON = "PYTHON", "Python Environment"
        TERMINAL = "TERMINAL", "Terminal"
        DATABASE = "DATABASE", "Database Environment"
        NETWORK = "NETWORK", "Networking Simulation"
        INTERACTIVE = "INTERACTIVE", "Interactive Learning Environment"

    name = models.CharField(max_length=200)
    environment_type = models.CharField(
        max_length=30,
        choices=EnvironmentType.choices,
    )
    description = models.TextField(blank=True)

    # Configuration used by the React virtual lab interface.
    configuration = models.JSONField(default=dict, blank=True)

    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


class LabExercise(models.Model):
    lesson = models.ForeignKey(
        AcademicLesson,
        on_delete=models.CASCADE,
        related_name="lab_exercises",
    )
    environment = models.ForeignKey(
        LabEnvironment,
        on_delete=models.PROTECT,
        related_name="exercises",
    )
    title = models.CharField(max_length=255)
    instructions = models.TextField()
    starter_data = models.JSONField(default=dict, blank=True)
    expected_outcome = models.JSONField(default=dict, blank=True)
    order = models.PositiveIntegerField(default=1)
    is_published = models.BooleanField(default=False)

    class Meta:
        ordering = ["order"]

    def __str__(self):
        return self.title


class LabSession(models.Model):

    class Status(models.TextChoices):
        STARTED = "STARTED", "Started"
        COMPLETED = "COMPLETED", "Completed"
        ABANDONED = "ABANDONED", "Abandoned"

    enrollment = models.ForeignKey(
        AcademicEnrollment,
        on_delete=models.CASCADE,
        related_name="lab_sessions",
    )
    exercise = models.ForeignKey(
        LabExercise,
        on_delete=models.CASCADE,
        related_name="sessions",
    )
    form_cycle = models.ForeignKey(
    'AcademicFormCycle', on_delete=models.PROTECT,
    null=True, blank=True, db_index=True,
    related_name='lab_sessions',  # customize for each model
)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.STARTED,
    )

    # Stores the learner's current virtual lab state.
    workspace_state = models.JSONField(default=dict, blank=True)

    started_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"{self.enrollment.student} - {self.exercise.title}"
    



class AcademicAssessment(models.Model):

    class AssessmentType(models.TextChoices):
        QUIZ = "QUIZ", "Quiz"
        ASSIGNMENT = "ASSIGNMENT", "Assignment"
        CLASS_TEST = "CLASS_TEST", "Class Test"
        MID_TERM = "MID_TERM", "Mid-Term Examination"
        FINAL_EXAM = "FINAL_EXAM", "Final Examination"
        PRACTICAL = "PRACTICAL", "Practical Examination"

    class AssessmentScope(models.TextChoices):
        LESSON = "LESSON", "Lesson Assessment"
        PRACTICAL = "PRACTICAL", "Practical Assessment"
        TERM = "TERM", "End of Term Examination"
        FORM = "FORM", "Overall Form Examination"

    # ========================================================
    # ACADEMIC RELATIONSHIPS
    # ========================================================

    subject = models.ForeignKey(
        AcademicSubject,
        on_delete=models.CASCADE,
        related_name="assessments",
    )

    lesson = models.ForeignKey(
        AcademicLesson,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assessments",
    )

# ============================================================
# QUESTION BANK CONFIGURATION
# ============================================================

    randomize_questions = models.BooleanField(
    default=False,
    help_text=(
        "Randomly select questions from the "
        "assessment question bank."
    ),
)

    questions_per_attempt = models.PositiveIntegerField(
    null=True,
    blank=True,
    help_text=(
        "Number of questions assigned to each attempt. "
        "Leave empty to use all available questions."
    ),
)

    shuffle_answer_options = models.BooleanField(
    default=True,
    help_text=(
        "Randomize the order of answer options "
        "for each assessment attempt."
    ),
)

    avoid_previous_questions = models.BooleanField(
    default=True,
    help_text=(
        "Prioritize questions that the student "
        "has not encountered in previous attempts."
    ),
)


    # ========================================================
    # ASSESSMENT INFORMATION
    # ========================================================

    title = models.CharField(max_length=255)

    description = models.TextField(blank=True)

    instructions = models.TextField(blank=True)

    assessment_type = models.CharField(
        max_length=20,
        choices=AssessmentType.choices,
        default=AssessmentType.QUIZ,
    )

    scope = models.CharField(
        max_length=20,
        choices=AssessmentScope.choices,
        default=AssessmentScope.LESSON,
        db_index=True,
    )

    # ========================================================
    # MARKS AND GRADING
    # ========================================================

    total_marks = models.PositiveIntegerField(
        default=10,
        validators=[
            MinValueValidator(1),
        ],
    )

    passing_score = models.PositiveIntegerField(
        default=40,
        validators=[
            MinValueValidator(1),
            MaxValueValidator(100),
        ],
        help_text="Passing percentage, not raw marks.",
    )

    is_required = models.BooleanField(
        default=True,
        help_text=(
            "Students must complete this assessment "
            "before academic progression."
        ),
    )

    counts_towards_grade = models.BooleanField(
        default=True,
        help_text=(
            "Include this assessment in the "
            "student's academic grade."
        ),
    )

    # ========================================================
    # EXAMINATION CONTROLS
    # ========================================================

    time_limit_minutes = models.PositiveIntegerField(
        null=True,
        blank=True,
        validators=[
            MinValueValidator(1),
        ],
    )

    max_attempts = models.PositiveIntegerField(
        null=True,
        blank=True,
        validators=[
            MinValueValidator(1),
        ],
        help_text=(
            "Maximum assessment attempts. "
            "Leave empty for unlimited attempts."
        ),
    )

    available_from = models.DateTimeField(
        null=True,
        blank=True,
    )

    available_until = models.DateTimeField(
        null=True,
        blank=True,
    )

    is_published = models.BooleanField(
        default=False,
        db_index=True,
    )

    # ========================================================
    # TIMESTAMPS
    # ========================================================

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        ordering = ["-created_at"]

        indexes = [
            models.Index(
                fields=[
                    "scope",
                    "is_published",
                    "is_required",
                ],
                name="acad_assessment_scope_idx",
            ),
        ]

    def clean(self):
        from django.core.exceptions import ValidationError

        super().clean()

        errors = {}

        if (
            self.available_from
            and self.available_until
            and self.available_until <= self.available_from
        ):
            errors["available_until"] = (
                "The closing date must be after "
                "the opening date."
            )

        if (
            self.lesson_id
            and self.subject_id
            and self.lesson.module.subject_id
            != self.subject_id
        ):
            errors["lesson"] = (
                "The lesson must belong to "
                "the selected subject."
            )

        if self.scope == self.AssessmentScope.LESSON:

            if not self.lesson_id:
                errors["lesson"] = (
                    "A lesson assessment must "
                    "belong to a lesson."
                )

            if self.total_marks != 10:
                errors["total_marks"] = (
                    "Every lesson assessment "
                    "must be worth 10 marks."
                )

        elif self.scope in (
            self.AssessmentScope.TERM,
            self.AssessmentScope.FORM,
        ):

            if self.lesson_id:
                errors["lesson"] = (
                    "Term and Form examinations "
                    "must not be linked to an "
                    "individual lesson."
                )

            if self.total_marks != 50:
                errors["total_marks"] = (
                    "Term and Form examinations "
                    "must be worth 50 marks."
                )

            if not self.is_required:
                errors["is_required"] = (
                    "Term and Form examinations "
                    "must be required."
                )

            if not self.counts_towards_grade:
                errors["counts_towards_grade"] = (
                    "Term and Form examinations "
                    "must contribute to the grade."
                )

            if (
                self.scope == self.AssessmentScope.FORM
                and self.subject_id
                and self.subject.term.term_number != 3
            ):
                errors["subject"] = (
                    "The overall Form examination "
                    "must be associated with Third Term."
                )

        if errors:
            raise ValidationError(errors)

    @property
    def is_lesson_assessment(self):
        return (
            self.scope
            == self.AssessmentScope.LESSON
        )

    @property
    def is_term_examination(self):
        return (
            self.scope
            == self.AssessmentScope.TERM
        )

    @property
    def is_form_examination(self):
        return (
            self.scope
            == self.AssessmentScope.FORM
        )

    @property
    def is_practical_assessment(self):
        return (
            self.scope
            == self.AssessmentScope.PRACTICAL
        )

    @property
    def term(self):
        return self.subject.term

    @property
    def level(self):
        return self.subject.term.level

    @property
    def curriculum(self):
        return self.subject.term.curriculum

    def __str__(self):
        return (
            f"{self.title} "
            f"({self.get_scope_display()})"
        )
    

    @property
    def question_bank_size(self):
        """
    Total number of available questions.
        """

        if not self.pk:
            return 0

        return self.questions.count()


    @property
    def effective_questions_per_attempt(self):
        """
    Number of questions that should be assigned
    to a new assessment attempt.
        """

        bank_size = self.question_bank_size

        if not self.randomize_questions:
            return bank_size

        if self.questions_per_attempt is None:
            return bank_size

        return self.questions_per_attempt


    @property
    def has_sufficient_question_bank(self):
        """
        Determine whether enough questions exist
        to create a complete assessment attempt.
        """

        required_count = (
        self.effective_questions_per_attempt
        )

        return (
        required_count > 0
        and self.question_bank_size >= required_count
        )


    def validate_question_bank_configuration(self):
        """
        Validate the random question selection settings.
        """

        from django.core.exceptions import ValidationError

        if (
        self.questions_per_attempt is not None
        and self.questions_per_attempt <= 0
        ):

            raise ValidationError({
            "questions_per_attempt": (
                "Questions per attempt must "
                "be greater than zero."
            )
            })

        if (
            self.randomize_questions
            and not self.questions_per_attempt
        ):

            raise ValidationError({
            "questions_per_attempt": (
                "Specify how many questions "
                "should be selected per attempt."
            )
            })

        if self.pk and self.is_published:

            if not self.has_sufficient_question_bank:

                raise ValidationError({
                "questions_per_attempt": (
                    "The question bank does not contain "
                    "enough questions for this assessment."
                )
            })






# ============================================================
# ACADEMIC ATTEMPT QUESTION
# AB TECH BRIDGE ACADEMY
# ============================================================




class AcademicGrade(models.Model):

    enrollment = models.ForeignKey(
        AcademicEnrollment,
        on_delete=models.CASCADE,
        related_name="grades",
    )
    grade_boundary = models.ForeignKey(
        "AcademicGradeBoundary",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="academic_grades"
    )

    term = models.ForeignKey(
        AcademicTerm,
        on_delete=models.PROTECT,
        related_name="student_grades",
    )

    subject = models.ForeignKey(
        AcademicSubject,
        on_delete=models.PROTECT,
        related_name="student_grades",
    )

    assessment = models.ForeignKey(
        AcademicAssessment,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="grades",
    )

    marks_obtained = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        default=0,
    )

    maximum_marks = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        default=100,
    )

    grade_letter = models.CharField(
        max_length=5,
        blank=True,
    )

    remarks = models.TextField(blank=True)

    graded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="academic_grades_given",
    )

    graded_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["term__term_number", "subject__order"]

    def __str__(self):
        return f"{self.enrollment.student} - {self.subject.name}"

class AcademicQuestion(models.Model):

    class QuestionType(models.TextChoices):
        SINGLE = "SINGLE", "Single Choice"
        MULTIPLE = "MULTIPLE", "Multiple Choice"
        TRUE_FALSE = "TRUE_FALSE", "True / False"
        SHORT_ANSWER = "SHORT_ANSWER", "Short Answer"
        ESSAY = "ESSAY", "Essay"

    assessment = models.ForeignKey(
        AcademicAssessment,
        on_delete=models.CASCADE,
        related_name="questions",
    )

    question = models.TextField()

    question_type = models.CharField(
        max_length=20,
        choices=QuestionType.choices,
        default=QuestionType.SINGLE,
    )

    is_active = models.BooleanField(
        default=True,
        db_index=True,
        help_text=(
            "Inactive questions are retained for historical "
            "attempts but excluded from new question selection."
        ),
    )

    points = models.PositiveIntegerField(default=1)

    order = models.PositiveIntegerField(default=1)

    explanation = models.TextField(blank=True)

    class Meta:
        ordering = ["order", "id"]

    def __str__(self):
        return self.question[:100]
    


class AcademicQuestionOption(models.Model):

    question = models.ForeignKey(
        AcademicQuestion,
        on_delete=models.CASCADE,
        related_name="options",
    )

    text = models.CharField(max_length=500)

    is_correct = models.BooleanField(default=False)

    order = models.PositiveIntegerField(default=1)

    class Meta:
        ordering = ["order", "id"]

    def __str__(self):
        return self.text    


class AcademicAssessmentAttempt(models.Model):

    class Status(models.TextChoices):
        IN_PROGRESS = "IN_PROGRESS", "In Progress"
        SUBMITTED = "SUBMITTED", "Submitted"
        GRADED = "GRADED", "Graded"
        EXPIRED = "EXPIRED", "Expired"
        CANCELLED = "CANCELLED", "Cancelled"

    enrollment = models.ForeignKey(
        AcademicEnrollment,
        on_delete=models.CASCADE,
        related_name="assessment_attempts",
    )

    assessment = models.ForeignKey(
        AcademicAssessment,
        on_delete=models.CASCADE,
        related_name="attempts",
    )
    form_cycle = models.ForeignKey(
    'AcademicFormCycle', on_delete=models.PROTECT,
    null=True, blank=True, db_index=True,
    related_name='assessment_attempts',  # customize for each model
)

    attempt_number = models.PositiveIntegerField(
        default=1,
    )

    # ========================================================
    # ORIGINAL QUESTION SCORE
    # ========================================================

    score = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        default=0,
    )

    raw_maximum_marks = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[
            MinValueValidator(0),
        ],
    )

    # ========================================================
    # NORMALIZED ACADEMIC SCORE
    # ========================================================

    normalized_score = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[
            MinValueValidator(0),
        ],
    )

    normalized_maximum_marks = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[
            MinValueValidator(0),
        ],
    )

    percentage = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[
            MinValueValidator(0),
            MaxValueValidator(100),
        ],
    )

    passed = models.BooleanField(
        null=True,
        blank=True,
    )

    # ========================================================
    # ATTEMPT STATUS
    # ========================================================

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.IN_PROGRESS,
        db_index=True,
    )

    is_resit = models.BooleanField(
        default=False,
    )

    is_locked = models.BooleanField(
        default=False,
        help_text=(
            "A finalized academic attempt must not "
            "be modified without an authorized "
            "academic correction."
        ),
    )

    # ========================================================
    # TIMESTAMPS
    # ========================================================

    started_at = models.DateTimeField(
        auto_now_add=True,
    )

    expires_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    submitted_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    graded_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    graded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="graded_academic_attempts",
    )

    feedback = models.TextField(blank=True)

    # Stores grading configuration at the time
    # this attempt was created or finalized.
    grading_snapshot = models.JSONField(
        default=dict,
        blank=True,
    )

    class Meta:
        ordering = ["-started_at"]

        constraints = [
            models.UniqueConstraint(
                fields=[
                    "enrollment",
                    "assessment",
                    "attempt_number",
                ],
                name="unique_academic_assessment_attempt",
            ),
            models.UniqueConstraint(
    fields=["form_cycle", "assessment"],
    condition=models.Q(status="IN_PROGRESS"),
    name="unique_active_acad_attempt",
),
        ]

        indexes = [
            models.Index(
                fields=[
                    "enrollment",
                    "status",
                ],
                name="acad_attempt_status_idx",
            ),
            models.Index(
                fields=[
                    "assessment",
                    "status",
                ],
                name="acad_assess_attempt_idx",
            ),
        ]

    @property
    def is_graded(self):
        return self.status == self.Status.GRADED

    @property
    def is_completed(self):
        return self.status in (
            self.Status.SUBMITTED,
            self.Status.GRADED,
        )

    @property
    def is_expired(self):
        if self.status == self.Status.EXPIRED:
            return True

        if (
            self.status == self.Status.IN_PROGRESS
            and self.expires_at
        ):
            return timezone.now() >= self.expires_at

        return False

    @property
    def remaining_seconds(self):
        if self.status != self.Status.IN_PROGRESS:
            return 0

        if not self.expires_at:
            return None

        remaining = (
            self.expires_at - timezone.now()
        ).total_seconds()

        return max(
            0,
            int(remaining),
        )

    def __str__(self):
        return (
            f"{self.enrollment.student} - "
            f"{self.assessment.title} - "
            f"Attempt {self.attempt_number}"
        )
    


# ============================================================
# ACADEMIC TERM RESULT
# ============================================================

class AcademicTermResult(models.Model):

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        IN_PROGRESS = "IN_PROGRESS", "In Progress"
        FINALIZED = "FINALIZED", "Finalized"

    enrollment = models.ForeignKey(
        AcademicEnrollment,
        on_delete=models.PROTECT,
        related_name="term_results",
    )

    term = models.ForeignKey(
        AcademicTerm,
        on_delete=models.PROTECT,
        related_name="student_results",
    )

    # ========================================================
    # ASSESSMENT COMPLETION
    # ========================================================

    required_assessments = models.PositiveIntegerField(
        default=0,
    )
    form_cycle = models.ForeignKey(
    "AcademicFormCycle",
    on_delete=models.PROTECT,
    related_name="term_results",
    null=True,
    blank=True,
    db_index=True,
)
    completed_assessments = models.PositiveIntegerField(
        default=0,
    )

    graded_assessments = models.PositiveIntegerField(
        default=0,
    )

    pending_assessments = models.PositiveIntegerField(
        default=0,
    )

    # ========================================================
    # LESSON ASSESSMENT MARKS
    # ========================================================

    lesson_marks_obtained = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0,
    )

    lesson_maximum_marks = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0,
    )

    # ========================================================
    # CONTINUOUS ASSESSMENT: 50 MARKS
    # ========================================================

    continuous_assessment_score = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=0,
        validators=[
            MinValueValidator(0),
            MaxValueValidator(50),
        ],
    )

    continuous_assessment_maximum = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=50,
    )

    # ========================================================
    # TERM EXAMINATION: 50 MARKS
    # ========================================================

    examination_score = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=0,
        validators=[
            MinValueValidator(0),
            MaxValueValidator(50),
        ],
    )

    examination_maximum = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=50,
    )

    # ========================================================
    # FINAL TERM RESULT: 100 MARKS
    # ========================================================

    total_score = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=0,
        validators=[
            MinValueValidator(0),
            MaxValueValidator(100),
        ],
    )

    grade_letter = models.CharField(
        max_length=10,
        blank=True,
    )

    remark = models.CharField(
        max_length=255,
        blank=True,
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
    )

    # ========================================================
    # IMMUTABLE ACADEMIC SNAPSHOT
    # ========================================================

    academic_snapshot = models.JSONField(
        default=dict,
        blank=True,
    )

    finalized_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    finalized_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="finalized_academic_term_results",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        ordering = [
            "term__term_number",
        ]

        constraints = [
            models.UniqueConstraint(
    fields=[
        "form_cycle",
        "term",
    ],
    name="unique_acad_term_result",
),
            models.CheckConstraint(
                condition=models.Q(
                    continuous_assessment_score__gte=0,
                    continuous_assessment_score__lte=50,
                ),
                name="acad_term_ca_valid",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    examination_score__gte=0,
                    examination_score__lte=50,
                ),
                name="acad_term_exam_valid",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    total_score__gte=0,
                    total_score__lte=100,
                ),
                name="acad_term_total_valid",
            ),
        ]

        indexes = [
            models.Index(
                fields=[
                    "enrollment",
                    "status",
                ],
                name="acad_term_result_idx",
            ),
        ]

    def clean(self):
        from django.core.exceptions import ValidationError

        super().clean()

        errors = {}

        if self.enrollment_id and self.term_id:

            if (
                self.enrollment.level_id
                != self.term.level_id
            ):
                errors["term"] = (
                    "The term must belong to "
                    "the enrolled academic level."
                )

            if (
                self.enrollment.curriculum_id
                != self.term.curriculum_id
            ):
                errors["term"] = (
                    "The term must belong to "
                    "the enrolled curriculum."
                )

        if self.status == self.Status.FINALIZED:

            if self.required_assessments == 0:
                errors["required_assessments"] = (
                    "A term must contain required "
                    "academic assessments."
                )

            if (
                self.graded_assessments
                < self.required_assessments
            ):
                errors["graded_assessments"] = (
                    "All required assessments "
                    "must be graded."
                )

            if self.pending_assessments:
                errors["pending_assessments"] = (
                    "Outstanding assessments "
                    "must be resolved."
                )

            expected_total = (
                self.continuous_assessment_score
                + self.examination_score
            )

            if self.total_score != expected_total:
                errors["total_score"] = (
                    "The term total must equal "
                    "continuous assessment plus "
                    "examination marks."
                )

            if not self.finalized_at:
                errors["finalized_at"] = (
                    "A finalized result requires "
                    "a finalization date."
                )

        if errors:
            raise ValidationError(errors)

    @property
    def is_finalized(self):
        return (
            self.status
            == self.Status.FINALIZED
        )

    @property
    def term_number(self):
        return self.term.term_number

    @property
    def completion_percentage(self):
        if not self.required_assessments:
            return 0

        return min(
            100,
            round(
                self.graded_assessments
                / self.required_assessments
                * 100,
                2,
            ),
        )

    def __str__(self):
        return (
            f"{self.enrollment.student} - "
            f"{self.term} - "
            f"{self.total_score}%"
        )
    


# ============================================================
# ACADEMIC FORM RESULT
# ============================================================

class AcademicFormResult(models.Model):

    class Status(models.TextChoices):

        IN_PROGRESS = (
            "IN_PROGRESS",
            "Academic Requirements In Progress",
        )

        EXAM_ELIGIBLE = (
            "EXAM_ELIGIBLE",
            "Eligible for Overall Examination",
        )

        EXAM_IN_PROGRESS = (
            "EXAM_IN_PROGRESS",
            "Overall Examination In Progress",
        )

        AWAITING_GRADING = (
            "AWAITING_GRADING",
            "Awaiting Examination Grading",
        )

        RESIT_REQUIRED = (
            "RESIT_REQUIRED",
            "Examination Resit Required",
        )

        PASSED = (
            "PASSED",
            "Form Successfully Completed",
        )

    enrollment = models.OneToOneField(
        AcademicEnrollment,
        on_delete=models.PROTECT,
        related_name="form_result",
    )

    # ========================================================
    # THREE TERM RESULTS
    # ========================================================

    first_term_score = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=0,
        validators=[
            MinValueValidator(0),
            MaxValueValidator(100),
        ],
    )

    second_term_score = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=0,
        validators=[
            MinValueValidator(0),
            MaxValueValidator(100),
        ],
    )

    third_term_score = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=0,
        validators=[
            MinValueValidator(0),
            MaxValueValidator(100),
        ],
    )

    term_average = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=0,
        validators=[
            MinValueValidator(0),
            MaxValueValidator(100),
        ],
    )

    # ========================================================
    # COMBINED TERM CONTRIBUTION: 50 MARKS
    # ========================================================

    continuous_assessment_score = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=0,
        validators=[
            MinValueValidator(0),
            MaxValueValidator(50),
        ],
    )

    continuous_assessment_maximum = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=50,
    )

    # ========================================================
    # OVERALL FORM EXAMINATION: 50 MARKS
    # ========================================================

    final_examination = models.ForeignKey(
        AcademicAssessment,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="academic_form_results",
    )

    final_examination_attempt = models.ForeignKey(
        AcademicAssessmentAttempt,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="finalized_form_results",
    )

    final_examination_score = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=0,
        validators=[
            MinValueValidator(0),
            MaxValueValidator(50),
        ],
    )

    final_examination_maximum = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=50,
    )

    # ========================================================
    # FINAL FORM RESULT
    # ========================================================

    overall_score = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[
            MinValueValidator(0),
            MaxValueValidator(100),
        ],
    )

    passing_score = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=40,
        validators=[
            MinValueValidator(1),
            MaxValueValidator(100),
        ],
    )

    grade_letter = models.CharField(
        max_length=10,
        blank=True,
    )

    remark = models.CharField(
        max_length=255,
        blank=True,
    )

    passed = models.BooleanField(
        default=False,
    )

    status = models.CharField(
        max_length=25,
        choices=Status.choices,
        default=Status.IN_PROGRESS,
        db_index=True,
    )

    # ========================================================
    # ELIGIBILITY AND ACADEMIC REQUIREMENTS
    # ========================================================

    required_terms = models.PositiveSmallIntegerField(
        default=3,
    )

    completed_terms = models.PositiveSmallIntegerField(
        default=0,
    )

    all_requirements_met = models.BooleanField(
        default=False,
    )

    eligibility_snapshot = models.JSONField(
        default=dict,
        blank=True,
    )

    exam_unlocked_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    # ========================================================
    # EXAMINATION RESIT CONTROL
    # ========================================================

    examination_attempts = models.PositiveIntegerField(
        default=0,
    )

    failed_attempts = models.PositiveIntegerField(
        default=0,
    )

    last_exam_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    last_failed_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    next_resit_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
    )

    # ========================================================
    # ACADEMIC PROMOTION
    # ========================================================

    next_level = models.ForeignKey(
        AcademicLevel,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="eligible_previous_form_results",
    )

    promotion_unlocked = models.BooleanField(
        default=False,
    )

    promoted_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    programme_completed = models.BooleanField(
        default=False,
    )

    # ========================================================
    # PERMANENT ACADEMIC RECORD
    # ========================================================

    academic_snapshot = models.JSONField(
        default=dict,
        blank=True,
    )

    grading_policy_snapshot = models.JSONField(
        default=dict,
        blank=True,
    )

    finalized_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        ordering = ["-created_at"]

        constraints = [
            models.CheckConstraint(
                condition=models.Q(
                    continuous_assessment_score__gte=0,
                    continuous_assessment_score__lte=50,
                ),
                name="acad_form_ca_valid",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    final_examination_score__gte=0,
                    final_examination_score__lte=50,
                ),
                name="acad_form_exam_valid",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(
                        overall_score__isnull=True,
                    )
                    | models.Q(
                        overall_score__gte=0,
                        overall_score__lte=100,
                    )
                ),
                name="acad_form_total_valid",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    completed_terms__lte=3,
                ),
                name="acad_form_terms_valid",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(
                        promotion_unlocked=False,
                    )
                    | models.Q(
                        passed=True,
                        status="PASSED",
                    )
                ),
                name="acad_form_promotion_valid",
            ),
        ]

        indexes = [
            models.Index(
                fields=[
                    "status",
                    "next_resit_at",
                ],
                name="acad_form_resit_idx",
            ),
        ]

    def clean(self):
        from django.core.exceptions import ValidationError

        super().clean()

        errors = {}

        if self.final_examination_id:

            examination = self.final_examination

            if examination.scope != "FORM":
                errors["final_examination"] = (
                    "The selected assessment must "
                    "be an overall Form examination."
                )

            if self.enrollment_id:

                if (
                    examination.subject.term.level_id
                    != self.enrollment.level_id
                ):
                    errors["final_examination"] = (
                        "The examination must belong "
                        "to the enrolled academic level."
                    )

                if (
                    examination.subject.term.curriculum_id
                    != self.enrollment.curriculum_id
                ):
                    errors["final_examination"] = (
                        "The examination must belong "
                        "to the enrolled curriculum."
                    )

        if self.final_examination_attempt_id:

            attempt = self.final_examination_attempt

            if (
                attempt.enrollment_id
                != self.enrollment_id
            ):
                errors["final_examination_attempt"] = (
                    "The attempt must belong "
                    "to this enrollment."
                )

            if (
                attempt.assessment_id
                != self.final_examination_id
            ):
                errors["final_examination_attempt"] = (
                    "The attempt must belong "
                    "to the selected examination."
                )

        if self.next_level_id and self.enrollment_id:

            current_level = self.enrollment.level

            if (
                self.next_level.programme_id
                != current_level.programme_id
            ):
                errors["next_level"] = (
                    "The next level must belong "
                    "to the same programme."
                )

            if (
                self.next_level.order
                <= current_level.order
            ):
                errors["next_level"] = (
                    "The next level must follow "
                    "the current academic level."
                )

        if self.all_requirements_met:

            if self.completed_terms != 3:
                errors["completed_terms"] = (
                    "All three terms must be completed."
                )

        if self.status == self.Status.PASSED:

            if not self.all_requirements_met:
                errors["all_requirements_met"] = (
                    "All academic requirements "
                    "must be satisfied."
                )

            if not self.passed:
                errors["passed"] = (
                    "A passed result must be "
                    "marked as passed."
                )

            if (
                self.overall_score is None
                or self.overall_score
                < self.passing_score
            ):
                errors["overall_score"] = (
                    "The overall score must meet "
                    "the promotion threshold."
                )

            if not self.final_examination_attempt_id:
                errors["final_examination_attempt"] = (
                    "A finalized examination "
                    "attempt is required."
                )

            elif (
                self.final_examination_attempt.status
                != "GRADED"
            ):
                errors["final_examination_attempt"] = (
                    "The examination attempt "
                    "must be graded."
                )

            if not self.finalized_at:
                errors["finalized_at"] = (
                    "A passed Form result must "
                    "have a finalization date."
                )

        if self.status == self.Status.RESIT_REQUIRED:

            if self.passed:
                errors["passed"] = (
                    "A passed student cannot "
                    "require a resit."
                )

            if not self.next_resit_at:
                errors["next_resit_at"] = (
                    "A resit availability date "
                    "must be specified."
                )

        if self.overall_score is not None:

            expected_score = (
                self.continuous_assessment_score
                + self.final_examination_score
            )

            if self.overall_score != expected_score:
                errors["overall_score"] = (
                    "The overall result must equal "
                    "the combined term contribution "
                    "plus the final examination score."
                )

        if errors:
            raise ValidationError(errors)

    @property
    def is_completed(self):
        return (
            self.status == self.Status.PASSED
            and self.passed
        )

    @property
    def is_resit_locked(self):

        if self.status != self.Status.RESIT_REQUIRED:
            return False

        if not self.next_resit_at:
            return True

        return timezone.now() < self.next_resit_at

    @property
    def resit_remaining_seconds(self):

        if not self.is_resit_locked:
            return 0

        if not self.next_resit_at:
            return None

        remaining = (
            self.next_resit_at
            - timezone.now()
        ).total_seconds()

        return max(
            0,
            int(remaining),
        )

    @property
    def can_start_examination(self):
        """
        Cached eligibility indicator.

        The examination start service must
        independently verify database requirements.
        """

        if self.passed:
            return False

        if not self.all_requirements_met:
            return False

        if self.completed_terms != 3:
            return False

        if not self.final_examination_id:
            return False

        if self.status == self.Status.EXAM_ELIGIBLE:
            return True

        if self.status == self.Status.RESIT_REQUIRED:
            return not self.is_resit_locked

        return False

    @property
    def can_access_next_level(self):
        return (
            self.passed
            and self.status == self.Status.PASSED
            and self.promotion_unlocked
            and self.next_level_id is not None
        )

    def __str__(self):
        return (
            f"{self.enrollment.student} - "
            f"{self.enrollment.level.name} - "
            f"{self.get_status_display()}"
        )

# ============================================================
# OVERALL FORM EXAMINATION RESULT HISTORY
# ============================================================

class AcademicFormExamResult(models.Model):

    class Outcome(models.TextChoices):
        PASSED = "PASSED", "Passed"
        FAILED = "FAILED", "Failed"

    form_result = models.ForeignKey(
        AcademicFormResult,
        on_delete=models.PROTECT,
        related_name="examination_history",
    )

    attempt = models.ForeignKey(
        "AcademicAssessmentAttempt",
        on_delete=models.PROTECT,
        related_name="form_exam_history_records",
    )
    form_cycle = models.ForeignKey(
    'AcademicFormCycle', on_delete=models.PROTECT,
    null=True, blank=True, db_index=True,
    related_name='exam_history_records',  # customize for each model
)

    attempt_number = models.PositiveIntegerField(
        default=1,
    )

    is_resit = models.BooleanField(
        default=False,
    )

    # Preserve the term contribution used
    # for this particular examination attempt.
    continuous_assessment_score = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        validators=[
            MinValueValidator(0),
            MaxValueValidator(50),
        ],
    )

    examination_score = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        validators=[
            MinValueValidator(0),
            MaxValueValidator(50),
        ],
    )

    overall_score = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        validators=[
            MinValueValidator(0),
            MaxValueValidator(100),
        ],
    )

    passing_score = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=40,
    )

    grade_letter = models.CharField(
        max_length=10,
    )

    outcome = models.CharField(
        max_length=10,
        choices=Outcome.choices,
        db_index=True,
    )

    resit_available_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    academic_snapshot = models.JSONField(
        default=dict,
        blank=True,
    )

    graded_at = models.DateTimeField(
        default=timezone.now,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:
        ordering = [
            "-attempt_number",
        ]

        constraints = [
            models.UniqueConstraint(
                fields=[
                    "form_result",
                    "attempt_number",
                ],
                name="unique_acad_form_exam_result",
            ),
        ]

    def clean(self):
        from django.core.exceptions import ValidationError

        super().clean()

        errors = {}

        if self.form_result_id and self.attempt_id:

            if (
                self.form_result.enrollment_id
                != self.attempt.enrollment_id
            ):
                errors["attempt"] = (
                    "The examination attempt must "
                    "belong to this student's "
                    "Form enrollment."
                )

            if (
                self.attempt.assessment.scope
                != "FORM"
            ):
                errors["attempt"] = (
                    "An overall Form examination "
                    "attempt is required."
                )

            if self.attempt.status != "GRADED":
                errors["attempt"] = (
                    "The examination attempt "
                    "must be graded."
                )

        expected_score = (
            self.continuous_assessment_score
            + self.examination_score
        )

        if self.overall_score != expected_score:
            errors["overall_score"] = (
                "The overall score must equal "
                "continuous assessment plus "
                "examination marks."
            )

        if self.outcome == self.Outcome.PASSED:

            if self.overall_score < self.passing_score:
                errors["outcome"] = (
                    "The score does not meet "
                    "the promotion threshold."
                )

            if self.resit_available_at:
                errors["resit_available_at"] = (
                    "A passed examination does "
                    "not require a resit."
                )

        elif self.outcome == self.Outcome.FAILED:

            if self.overall_score >= self.passing_score:
                errors["outcome"] = (
                    "The score meets the "
                    "promotion threshold."
                )

            if not self.resit_available_at:
                errors["resit_available_at"] = (
                    "A failed examination must "
                    "have a resit availability date."
                )

        if errors:
            raise ValidationError(errors)

    @property
    def passed(self):
        return self.outcome == self.Outcome.PASSED

    def __str__(self):
        return (
            f"{self.form_result.enrollment.student} - "
            f"Attempt {self.attempt_number} - "
            f"{self.overall_score}%"
        )
    




class AcademicAttemptQuestion(models.Model):
    """
    Stores the exact questions assigned to an
    individual academic assessment attempt.

    This ensures that:

    - Refreshing an assessment does not change questions.
    - Retakes can prioritize unseen questions.
    - Question order remains stable.
    - Answer option order remains stable.
    - Raw maximum marks remain consistent.
    - Historical academic records remain auditable.
    """

    attempt = models.ForeignKey(
        "AcademicAssessmentAttempt",
        on_delete=models.CASCADE,
        related_name="assigned_questions",
    )

    question = models.ForeignKey(
        "AcademicQuestion",
        on_delete=models.PROTECT,
        related_name="attempt_assignments",
    )

    order = models.PositiveIntegerField(
        default=1,
    )

    question_text = models.TextField()

    question_type = models.CharField(
        max_length=30,
    )

    maximum_points = models.DecimalField(
        max_digits=10,
        decimal_places=2,
    )

    explanation = models.TextField(
        blank=True,
        default="",
    )

    option_order = models.JSONField(
        default=list,
        blank=True,
        help_text=(
            "Frozen ordering of answer option IDs."
        ),
    )

    option_snapshot = models.JSONField(
        default=list,
        blank=True,
        help_text=(
            "Frozen answer options for this attempt."
        ),
    )

    correct_option_ids = models.JSONField(
        default=list,
        blank=True,
        help_text=(
            "Correct option IDs captured when "
            "the attempt was created. "
            "Never expose before grading."
        ),
    )

    assigned_at = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:

        ordering = [
            "order",
            "id",
        ]

        constraints = [

            models.UniqueConstraint(
                fields=[
                    "attempt",
                    "question",
                ],
                name="unique_academic_attempt_question",
            ),

            models.UniqueConstraint(
                fields=[
                    "attempt",
                    "order",
                ],
                name="unique_academic_attempt_question_order",
            ),

            models.CheckConstraint(
                condition=models.Q(
                    maximum_points__gt=0,
                ),
                name="academic_attempt_question_positive_marks",
            ),
        ]

        indexes = [

            models.Index(
    fields=["attempt", "order"],
    name="acad_attempt_q_order_idx",
),

            models.Index(
                fields=[
                    "question",
                    "assigned_at",


                ],
                name="acad_question_assigned_idx",
            ),
        ]

    def __str__(self):

        return (
            f"Attempt {self.attempt_id} | "
            f"Question {self.question_id} | "
            f"Position {self.order}"
        )

    def clean(self):

        from django.core.exceptions import (
            ValidationError,
        )

        super().clean()

        errors = {}

        if self.maximum_points <= 0:

            errors["maximum_points"] = (
                "Question marks must be positive."
            )

        if (
            self.attempt_id
            and self.question_id
        ):

            if (
                self.question.assessment_id
                != self.attempt.assessment_id
            ):

                errors["question"] = (
                    "The question must belong to "
                    "the attempt's assessment."
                )

        if self.question_type not in {
            "SINGLE",
            "MULTIPLE",
            "TRUE_FALSE",
            "SHORT_ANSWER",
            "ESSAY",
        }:

            errors["question_type"] = (
                "Unsupported question type."
            )

        if errors:

            raise ValidationError(errors)

    @property
    def is_objective(self):

        return self.question_type in {
            "SINGLE",
            "MULTIPLE",
            "TRUE_FALSE",
        }

    @property
    def requires_teacher_grading(self):

        return self.question_type in {
            "SHORT_ANSWER",
            "ESSAY",
        }






# ============================================================
# ACADEMIC PROGRESSION AND PROMOTION
# ============================================================

class AcademicProgression(models.Model):

    class Decision(models.TextChoices):

        PROMOTED = (
            "PROMOTED",
            "Promoted",
        )

        REPEATED = (
            "REPEATED",
            "Repeat Level",
        )

        COMPLETED = (
            "COMPLETED",
            "Programme Completed",
        )

        WITHDRAWN = (
            "WITHDRAWN",
            "Withdrawn",
        )

    from_enrollment = models.OneToOneField(
        AcademicEnrollment,
        on_delete=models.PROTECT,
        related_name="progression",
    )

    to_enrollment = models.ForeignKey(
        AcademicEnrollment,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="previous_progressions",
    )

    form_result = models.OneToOneField(
        "AcademicFormResult",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="academic_progression",
    )

    next_level = models.ForeignKey(
        AcademicLevel,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="academic_promotions",
    )

    decision = models.CharField(
        max_length=20,
        choices=Decision.choices,
        db_index=True,
    )

    previous_average = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        null=True,
        blank=True,
    )

    promotion_score = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[
            MinValueValidator(0),
            MaxValueValidator(100),
        ],
    )

    is_automatic = models.BooleanField(
        default=False,
    )

    is_accepted = models.BooleanField(
        default=False,
    )

    accepted_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    remarks = models.TextField(
        blank=True,
    )

    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="approved_academic_progressions",
    )

    decision_date = models.DateTimeField(
        default=timezone.now,
    )

    academic_snapshot = models.JSONField(
        default=dict,
        blank=True,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:
        ordering = [
            "-decision_date",
        ]

    def clean(self):
        from django.core.exceptions import ValidationError

        super().clean()

        errors = {}

        if self.form_result_id:

            if (
                self.form_result.enrollment_id
                != self.from_enrollment_id
            ):
                errors["form_result"] = (
                    "The Form result must belong "
                    "to the original enrollment."
                )

            if self.decision in (
                self.Decision.PROMOTED,
                self.Decision.COMPLETED,
            ):

                if not self.form_result.passed:
                    errors["form_result"] = (
                        "A student must pass the "
                        "Form before promotion."
                    )

        if self.next_level_id and self.from_enrollment_id:

            current_level = self.from_enrollment.level

            if (
                self.next_level.programme_id
                != current_level.programme_id
            ):
                errors["next_level"] = (
                    "The next level must belong "
                    "to the same programme."
                )

            if (
                self.next_level.order
                <= current_level.order
            ):
                errors["next_level"] = (
                    "The next level must follow "
                    "the current level."
                )

        if self.to_enrollment_id:

            if (
                self.to_enrollment.student_id
                != self.from_enrollment.student_id
            ):
                errors["to_enrollment"] = (
                    "Both enrollments must "
                    "belong to the same student."
                )

            if (
                self.to_enrollment.organization_id
                != self.from_enrollment.organization_id
            ):
                errors["to_enrollment"] = (
                    "Both enrollments must belong "
                    "to the same organization."
                )

            if (
                self.next_level_id
                and self.to_enrollment.level_id
                != self.next_level_id
            ):
                errors["to_enrollment"] = (
                    "The destination enrollment "
                    "must match the promoted level."
                )

        if (
            self.decision == self.Decision.PROMOTED
            and self.is_automatic
            and not self.next_level_id
        ):
            errors["next_level"] = (
                "An automatic promotion must "
                "identify the next level."
            )

        if errors:
            raise ValidationError(errors)

    @property
    def can_accept_promotion(self):
        return (
            self.decision == self.Decision.PROMOTED
            and self.next_level_id is not None
            and not self.is_accepted
            and self.to_enrollment_id is None
            and self.form_result_id is not None
            and self.form_result.passed
        )

    def __str__(self):
        return (
            f"{self.from_enrollment.student} - "
            f"{self.get_decision_display()}"
        )




# ============================================================
# ACADEMIC FORM CERTIFICATE
# ============================================================

class AcademicCertificate(models.Model):

    enrollment = models.OneToOneField(
        AcademicEnrollment,
        on_delete=models.CASCADE,
        related_name="certificate",
    )

    form_result = models.OneToOneField(
        "AcademicFormResult",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="certificate",
    )

    certificate_number = models.CharField(
        max_length=100,
        unique=True,
    )

    verification_code = models.CharField(
        max_length=100,
        unique=True,
    )

    certificate_title = models.CharField(
        max_length=255,
        default="Certificate of Academic Completion",
    )

    recipient_name = models.CharField(
        max_length=255,
        blank=True,
    )

    programme_name = models.CharField(
        max_length=255,
        blank=True,
    )

    level_name = models.CharField(
        max_length=150,
        blank=True,
    )

    final_score = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[
            MinValueValidator(0),
            MaxValueValidator(100),
        ],
    )

    grade_letter = models.CharField(
        max_length=10,
        blank=True,
    )

    academic_snapshot = models.JSONField(
        default=dict,
        blank=True,
    )

    issued_at = models.DateTimeField(
        default=timezone.now,
    )

    certificate_file = models.FileField(
        upload_to="learning/academic/certificates/",
        blank=True,
        null=True,
    )

    is_valid = models.BooleanField(
        default=True,
        db_index=True,
    )

    issued_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="issued_academic_certificates",
    )

    revoked_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    revocation_reason = models.TextField(
        blank=True,
    )

    class Meta:
        ordering = [
            "-issued_at",
        ]

    def clean(self):
        from django.core.exceptions import ValidationError

        super().clean()

        errors = {}

        if self.form_result_id:

            if (
                self.form_result.enrollment_id
                != self.enrollment_id
            ):
                errors["form_result"] = (
                    "The Form result must belong "
                    "to this certificate enrollment."
                )

            if not self.form_result.passed:
                errors["form_result"] = (
                    "A certificate can only be "
                    "issued for a passed Form."
                )

            if (
                self.final_score is not None
                and self.final_score
                != self.form_result.overall_score
            ):
                errors["final_score"] = (
                    "The certificate score must "
                    "match the finalized Form result."
                )

        if errors:
            raise ValidationError(errors)

    @property
    def has_downloadable_file(self):
        return bool(
            self.certificate_file
        )

    def __str__(self):
        return self.certificate_number
    





class AcademicStudentAnswer(models.Model):

    attempt = models.ForeignKey(
        AcademicAssessmentAttempt,
        on_delete=models.CASCADE,
        related_name="answers",
    )

    question = models.ForeignKey(
        AcademicQuestion,
        on_delete=models.CASCADE,
        related_name="student_answers",
    )

    selected_options = models.ManyToManyField(
        AcademicQuestionOption,
        blank=True,
        related_name="student_answers",
    )

    answer_text = models.TextField(blank=True)

    is_correct = models.BooleanField(default=False)

    points_awarded = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        default=0,
    )

    teacher_feedback = models.TextField(blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["attempt", "question"],
                name="unique_academic_student_answer",
            )
        ]

    def __str__(self):
        return f"{self.attempt} - {self.question}"
    


      
class AcademicTeachingAssignment(models.Model):

    academic_class = models.ForeignKey(
        AcademicClass,
        on_delete=models.CASCADE,
        related_name="teaching_assignments",
    )

    subject = models.ForeignKey(
        AcademicSubject,
        on_delete=models.CASCADE,
        related_name="teaching_assignments",
    )

    teacher = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        blank=True,
        related_name="academic_teaching_assignments",
    )

    assigned_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="created_teaching_assignments",
    )

    assigned_at = models.DateTimeField(auto_now_add=True)

    is_active = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=[
                    "academic_class",
                    "subject",
                    "teacher",
                ],
                name="unique_class_subject_teacher",
            )
        ]

    def __str__(self):
        return f"{self.teacher} - {self.subject} - {self.academic_class}"
    



class AcademicLessonProgress(models.Model):

    enrollment = models.ForeignKey(
        AcademicEnrollment,
        on_delete=models.CASCADE,
        related_name="lesson_progress",
    )

    lesson = models.ForeignKey(
        AcademicLesson,
        on_delete=models.CASCADE,
        related_name="student_progress",
    )

    completed = models.BooleanField(default=False)

    progress_percentage = models.PositiveIntegerField(
        default=0,
        validators=[
            MinValueValidator(0),
            MaxValueValidator(100),
        ],
    )
    form_cycle = models.ForeignKey(
    'AcademicFormCycle', on_delete=models.PROTECT,
    null=True, blank=True, db_index=True,
    related_name='lesson_progress_records',  # customize for each model
)

    last_position_seconds = models.PositiveIntegerField(default=0)

    started_at = models.DateTimeField(null=True, blank=True)

    completed_at = models.DateTimeField(null=True, blank=True)

    time_spent_seconds = models.PositiveIntegerField(default=0)

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["updated_at"]
        constraints = [
            models.UniqueConstraint(
    fields=["form_cycle", "lesson"],
    name="unique_academic_lesson_progress",
),
        ]

    def __str__(self):
        return f"{self.enrollment.student} - {self.lesson.title}"

    def mark_started(self):
        if not self.started_at:
            self.started_at = timezone.now()

        self.save(update_fields=["started_at", "updated_at"])

    def mark_completed(self):
        self.completed = True
        self.progress_percentage = 100
        self.completed_at = timezone.now()

        self.save(
            update_fields=[
                "completed",
                "progress_percentage",
                "completed_at",
                "updated_at",
            ]
        )
class LabSubmission(models.Model):
    session = models.ForeignKey(
        LabSession,
        on_delete=models.CASCADE,
        related_name="submissions",
    )
    submitted_data = models.JSONField(default=dict, blank=True)
    feedback = models.TextField(blank=True)
    score = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        null=True,
        blank=True,
    )
    submitted_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Submission - {self.session}"

class AcademicAssignment(models.Model):
    ASSIGNMENT_TYPES = [
        ("homework", "Homework"),
        ("project", "Project"),
        ("take_home", "Take-home Assignment"),
        ("practical", "Practical Assignment"),
        ("research", "Research"),
        ("other", "Other"),
    ]

    STATUS_CHOICES = [
        ("draft", "Draft"),
        ("published", "Published"),
        ("closed", "Closed"),
    ]

    academic_class = models.ForeignKey(
        "AcademicClass",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="assignments"
    )

    subject = models.ForeignKey(
        "AcademicSubject",
        on_delete=models.CASCADE,
        related_name="assignments"
    )

    lesson = models.ForeignKey(
        "AcademicLesson",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assignments"
    )

    teacher = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_academic_assignments"
    )

    title = models.CharField(max_length=255)
    description = models.TextField()

    assignment_type = models.CharField(
        max_length=20,
        choices=ASSIGNMENT_TYPES,
        default="homework"
    )

    attachment = models.FileField(
        upload_to="academic/assignments/",
        null=True,
        blank=True
    )

    total_marks = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        default=100
    )

    due_date = models.DateTimeField(null=True, blank=True)

    allow_late_submission = models.BooleanField(default=False)

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="draft"
    )

    published_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title
    def clean(self):
        from django.core.exceptions import ValidationError

        if self.subject_id and self.academic_class_id:
            class_level = self.academic_class.level
            subject_term = self.subject.term

            if subject_term.level_id != class_level.id:
                raise ValidationError(
                    "The subject does not belong to this class level."
                )

        if self.total_marks <= 0:
            raise ValidationError(
                "Total marks must be greater than zero."
            )


class AcademicSubmission(models.Model):
    STATUS_CHOICES = [
        ("submitted", "Submitted"),
        ("late", "Late Submission"),
        ("graded", "Graded"),
        ("returned", "Returned for Correction"),
    ]

    assignment = models.ForeignKey(
        AcademicAssignment,
        on_delete=models.CASCADE,
        related_name="submissions"
    )

    enrollment = models.ForeignKey(
        "AcademicEnrollment",
        on_delete=models.CASCADE,
        related_name="assignment_submissions"
    )

    submission_text = models.TextField(blank=True)

    attachment = models.FileField(
        upload_to="academic/submissions/",
        null=True,
        blank=True
    )

    submitted_at = models.DateTimeField(auto_now_add=True)

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="submitted"
    )

    marks_obtained = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        null=True,
        blank=True
    )

    teacher_feedback = models.TextField(blank=True)

    graded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="graded_academic_submissions"
    )

    graded_at = models.DateTimeField(null=True, blank=True)

    updated_at = models.DateTimeField(auto_now=True)

    
    class Meta:
        ordering = ["-submitted_at"]
        constraints = [
        models.UniqueConstraint(
            fields=["assignment", "enrollment"],
            name="unique_assignment_student_submission",
        )
    ]    

    def __str__(self):
        return f"{self.assignment.title} - {self.enrollment.student}"
        



from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone


class AcademicClassAnnouncement(models.Model):

    class AnnouncementType(models.TextChoices):
        GENERAL = "GENERAL", "General Announcement"
        ACADEMIC = "ACADEMIC", "Academic Notice"
        EXAM = "EXAM", "Examination"
        ASSIGNMENT = "ASSIGNMENT", "Assignment"
        EVENT = "EVENT", "School Event"
        URGENT = "URGENT", "Urgent Notice"
        HOLIDAY = "HOLIDAY", "Holiday"
        OTHER = "OTHER", "Other"

    # The announcement targets an entire academic level,
    # not an individual classroom.
    level = models.ForeignKey(
        "AcademicLevel",
        on_delete=models.CASCADE,
        related_name="announcements",
    )

    # Optional academic-year restriction.
    # If empty, the announcement is not restricted to one year.
    academic_year = models.ForeignKey(
        "AcademicYear",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="announcements",
    )

    # Optional curriculum restriction.
    # If empty, the announcement is not restricted to one curriculum.
    curriculum = models.ForeignKey(
        "CurriculumVersion",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="announcements",
    )

    # Teacher or administrator responsible for the announcement.
    teacher = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="academic_announcements",
    )

    title = models.CharField(
        max_length=255,
    )

    message = models.TextField()

    announcement_type = models.CharField(
        max_length=20,
        choices=AnnouncementType.choices,
        default=AnnouncementType.GENERAL,
        db_index=True,
    )

    attachment = models.FileField(
        upload_to="academic/announcements/%Y/%m/",
        null=True,
        blank=True,
    )

    # Display and publication controls.
    is_pinned = models.BooleanField(
        default=False,
        db_index=True,
    )

    is_published = models.BooleanField(
        default=False,
        db_index=True,
    )

    # Optional future publication time.
    scheduled_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    # Actual publication timestamp.
    published_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    # Announcement automatically becomes invisible after this time.
    expires_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    # Audit timestamps.
    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        ordering = [
            "-is_pinned",
            "-published_at",
            "-created_at",
        ]

        indexes = [
            models.Index(
                fields=["level", "is_published"],
                name="acad_ann_level_pub_idx",
            ),
            models.Index(
                fields=["academic_year", "curriculum"],
                name="acad_ann_year_curr_idx",
            ),
            models.Index(
                fields=["scheduled_at", "expires_at"],
                name="acad_ann_schedule_idx",
            ),
        ]

        verbose_name = "Academic Announcement"
        verbose_name_plural = "Academic Announcements"

    def clean(self):
        super().clean()

        if (
            self.scheduled_at
            and self.expires_at
            and self.expires_at <= self.scheduled_at
        ):
            raise ValidationError({
                "expires_at": (
                    "The expiry date must be later than the scheduled publication date."
                )
            })

        if (
            self.published_at
            and self.expires_at
            and self.expires_at <= self.published_at
        ):
            raise ValidationError({
                "expires_at": (
                    "The expiry date must be later than the publication date."
                )
            })

    @property
    def is_expired(self):
        return bool(
            self.expires_at
            and self.expires_at <= timezone.now()
        )

    @property
    def is_scheduled(self):
        return bool(
            self.is_published
            and self.scheduled_at
            and self.scheduled_at > timezone.now()
        )

    @property
    def is_visible(self):
        now = timezone.now()

        return (
            self.is_published
            and (
                self.scheduled_at is None
                or self.scheduled_at <= now
            )
            and (
                self.expires_at is None
                or self.expires_at > now
            )
        )

    def __str__(self):
        return f"{self.title} — {self.level}"

    


class AcademicLessonResource(models.Model):
    RESOURCE_TYPES = [
        ("document", "Document"),
        ("image", "Image"),
        ("video", "Video"),
        ("audio", "Audio"),
        ("link", "External Link"),
        ("other", "Other"),
    ]

    lesson = models.ForeignKey(
        "AcademicLesson",
        on_delete=models.CASCADE,
        related_name="resources"
    )

    title = models.CharField(max_length=255)
    description = models.TextField(blank=True)

    resource_type = models.CharField(
        max_length=20,
        choices=RESOURCE_TYPES,
        default="document"
    )

    file = models.FileField(
        upload_to="academic/lesson_resources/",
        null=True,
        blank=True
    )

    external_url = models.URLField(blank=True)

    order = models.PositiveIntegerField(default=0)

    is_downloadable = models.BooleanField(default=True)
    is_published = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["order", "id"]

    def __str__(self):
        return self.title




class AcademicGradingScale(models.Model):
    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.CASCADE,
        related_name="academic_grading_scales"
    )

    name = models.CharField(max_length=150)

    description = models.TextField(blank=True)

    is_default = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]
        unique_together = ["organization", "name"]

    def __str__(self):
        return self.name


class AcademicGradeBoundary(models.Model):
    grading_scale = models.ForeignKey(
        AcademicGradingScale,
        on_delete=models.CASCADE,
        related_name="boundaries"
    )

    grade_letter = models.CharField(max_length=10)

    minimum_score = models.DecimalField(
        max_digits=5,
        decimal_places=2
    )

    maximum_score = models.DecimalField(
        max_digits=5,
        decimal_places=2
    )

    remark = models.CharField(max_length=100, blank=True)

    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["-minimum_score"]

    def __str__(self):
        return (
            f"{self.grade_letter}: "
            f"{self.minimum_score}-{self.maximum_score}"
        )

    def clean(self):
        from django.core.exceptions import ValidationError

        if self.minimum_score > self.maximum_score:
            raise ValidationError(
                "Minimum score cannot exceed maximum score."
            )

        if self.minimum_score < 0 or self.maximum_score > 100:
            raise ValidationError(
                "Grade boundaries must be between 0 and 100."
            )


class AcademicTimetableEntry(models.Model):
    DAYS_OF_WEEK = [
        (0, "Monday"),
        (1, "Tuesday"),
        (2, "Wednesday"),
        (3, "Thursday"),
        (4, "Friday"),
        (5, "Saturday"),
        (6, "Sunday"),
    ]

    academic_class = models.ForeignKey(
        "AcademicClass",
        on_delete=models.CASCADE,
        related_name="timetable_entries"
    )

    subject = models.ForeignKey(
        "AcademicSubject",
        on_delete=models.CASCADE,
        related_name="timetable_entries"
    )

    teacher = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="academic_timetable_entries"
    )

    term = models.ForeignKey(
        "AcademicTerm",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="timetable_entries"
    )

    day_of_week = models.PositiveSmallIntegerField(
        choices=DAYS_OF_WEEK
    )

    start_time = models.TimeField()
    end_time = models.TimeField()

    room = models.CharField(max_length=100, blank=True)

    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["day_of_week", "start_time"]

    def __str__(self):
        return (
            f"{self.academic_class} - "
            f"{self.subject} - {self.get_day_of_week_display()}"
        )

    def clean(self):
        from django.core.exceptions import ValidationError

        if self.start_time and self.end_time:
            if self.start_time >= self.end_time:
                raise ValidationError(
                    "End time must be later than start time."
                )                
            



class AcademicTranscript(models.Model):

    class TranscriptType(models.TextChoices):
        FORM = "FORM", "Form Transcript"
        CUMULATIVE = "CUMULATIVE", "Cumulative Transcript"

    organization = models.ForeignKey(
        "SchoolProfile",
        on_delete=models.CASCADE,
        related_name="academic_transcripts",
    )

    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="academic_transcripts",
    )

    # Required for individual Form transcripts.
    # Left empty for cumulative transcripts.
    enrollment = models.ForeignKey(
        "AcademicEnrollment",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="transcripts",
    )

    transcript_type = models.CharField(
        max_length=20,
        choices=TranscriptType.choices,
        default=TranscriptType.FORM,
    )
    form_result = models.OneToOneField(
    "AcademicFormResult",
    on_delete=models.PROTECT,
    null=True,
    blank=True,
    related_name="transcript",
)

    programme = models.ForeignKey(
    AcademicProgramme,
    on_delete=models.PROTECT,
    null=True,
    blank=True,
    related_name="academic_transcripts",
)

    overall_average = models.DecimalField(
    max_digits=5,
    decimal_places=2,
    null=True,
    blank=True,
    validators=[
        MinValueValidator(0),
        MaxValueValidator(100),
    ],
)

    total_forms_completed = models.PositiveIntegerField(
    default=0,
)

    academic_policy_version = models.CharField(
    max_length=50,
    default="ABTBA-2026-V1",
)

    transcript_number = models.CharField(
        max_length=100,
        unique=True,
    )

    verification_code = models.CharField(
        max_length=100,
        unique=True,
    )

    # Stores the student's results and academic details
    # as they appeared when this transcript was issued.
    academic_snapshot = models.JSONField(default=dict, blank=True)

    file = models.FileField(
        upload_to="academic/transcripts/",
        null=True,
        blank=True,
    )

    issued_at = models.DateTimeField(default=timezone.now)

    issued_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="issued_academic_transcripts",
    )

    is_valid = models.BooleanField(default=True)

    remarks = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-issued_at"]
        indexes = [
            models.Index(fields=["student", "transcript_type"]),
            models.Index(fields=["organization", "issued_at"]),
        ]
        constraints = [
    models.UniqueConstraint(
        fields=["enrollment"],
        condition=models.Q(
            transcript_type="FORM",
        ),
        name="unique_form_transcript",
    ),
]

    def __str__(self):
        return f"{self.transcript_number} - {self.student}"

    def clean(self):
        from django.core.exceptions import ValidationError

        if self.transcript_type == self.TranscriptType.FORM:
            if not self.enrollment:
                raise ValidationError(
                    "A Form transcript must be linked to an academic enrollment."
                )

            if self.enrollment.student_id != self.student_id:
                raise ValidationError(
                    "The enrollment must belong to this student."
                )

            if (
    self.enrollment.organization_id
    != self.organization.organization_id
):
                raise ValidationError(
                    "The enrollment must belong to this organization."
                )

        elif self.transcript_type == self.TranscriptType.CUMULATIVE:
            if self.enrollment:
                raise ValidationError(
                    "A cumulative transcript must not be linked to a single enrollment."
                )
        if self.form_result_id:

            if self.transcript_type != self.TranscriptType.FORM:
                raise ValidationError(
            "Only a Form transcript can be linked "
            "to an individual Form result."
        )

            if (
                self.form_result.enrollment_id
        != self.enrollment_id
    ):
                raise ValidationError(
            "The Form result must belong "
            "to the transcript enrollment."
        )

            if not self.form_result.passed:
                raise ValidationError(
            "An official Form transcript requires "
            "a successfully completed Form."
        )                










# ============================================================
# ACADEMIC LESSON REVIEWS
# ============================================================

class AcademicLessonReview(models.Model):

    class ModerationStatus(models.TextChoices):
        PUBLISHED = "PUBLISHED", "Published"
        HIDDEN = "HIDDEN", "Hidden"

    lesson = models.ForeignKey(
        AcademicLesson,
        on_delete=models.CASCADE,
        related_name="reviews",
    )

    enrollment = models.ForeignKey(
        AcademicEnrollment,
        on_delete=models.CASCADE,
        related_name="lesson_reviews",
    )

    rating = models.PositiveSmallIntegerField(
        validators=[
            MinValueValidator(1),
            MaxValueValidator(5),
        ],
    )

    title = models.CharField(
        max_length=200,
        blank=True,
    )

    review = models.TextField(
        max_length=5000,
    )

    # Teacher response
    teacher_response = models.TextField(
        max_length=5000,
        blank=True,
    )

    responded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="academic_lesson_review_responses",
    )

    responded_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    # Moderation
    moderation_status = models.CharField(
        max_length=20,
        choices=ModerationStatus.choices,
        default=ModerationStatus.PUBLISHED,
        db_index=True,
    )

    moderated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="moderated_academic_lesson_reviews",
    )

    moderated_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    moderation_note = models.CharField(
        max_length=500,
        blank=True,
    )

    # Engagement statistics
    helpful_count = models.PositiveIntegerField(
        default=0,
    )

    # Audit timestamps
    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    edited_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    class Meta:
        ordering = ["-created_at"]

        constraints = [
            models.UniqueConstraint(
                fields=["enrollment", "lesson"],
                name="unique_enrollment_lesson_review",
            ),
            models.CheckConstraint(
                condition=models.Q(rating__gte=1, rating__lte=5),
                name="academic_lesson_review_rating_range",
            ),
        ]

        indexes = [
            models.Index(
                fields=["lesson", "moderation_status", "-created_at"],
                name="acad_review_lesson_status_idx",
            ),
            models.Index(
                fields=["enrollment", "created_at"],
                name="acad_review_enroll_date_idx",
            ),
            models.Index(
                fields=["lesson", "rating"],
                name="acad_review_lesson_rating_idx",
            ),
        ]

        verbose_name = "Academic Lesson Review"
        verbose_name_plural = "Academic Lesson Reviews"

    def clean(self):
        super().clean()

        if self.enrollment_id and self.lesson_id:

            enrollment = self.enrollment
            lesson = self.lesson

            if (
                lesson.module.subject.term.curriculum_id
                != enrollment.curriculum_id
            ):
                raise ValidationError({
                    "lesson": (
                        "This lesson does not belong to the student's curriculum."
                    )
                })

            if (
                lesson.module.subject.term.level_id
                != enrollment.level_id
            ):
                raise ValidationError({
                    "lesson": (
                        "This lesson does not belong to the student's academic level."
                    )
                })

        if not self.review or not self.review.strip():
            raise ValidationError({
                "review": "Please provide written feedback."
            })

        if self.responded_by_id and not self.teacher_response.strip():
            raise ValidationError({
                "teacher_response": (
                    "A teacher response cannot have an empty message."
                )
            })

    @property
    def student(self):
        return self.enrollment.student

    @property
    def student_name(self):
        return self.enrollment.student.get_full_name() or str(
            self.enrollment.student
        )

    @property
    def is_published(self):
        return self.moderation_status == self.ModerationStatus.PUBLISHED

    def __str__(self):
        return (
            f"{self.enrollment.student} - "
            f"{self.lesson.title} - "
            f"{self.rating}/5"
        )


class AcademicLessonReviewHelpful(models.Model):

    review = models.ForeignKey(
        AcademicLessonReview,
        on_delete=models.CASCADE,
        related_name="helpful_votes",
    )

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="academic_lesson_review_votes",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:
        ordering = ["-created_at"]

        constraints = [
            models.UniqueConstraint(
                fields=["review", "user"],
                name="unique_user_lesson_review_vote",
            )
        ]

        indexes = [
            models.Index(
                fields=["review", "created_at"],
                name="acad_review_vote_date_idx",
            ),
        ]

        verbose_name = "Lesson Review Helpful Vote"
        verbose_name_plural = "Lesson Review Helpful Votes"

    def __str__(self):
        return f"{self.user} found review {self.review_id} helpful"




class AcademicLessonNote(models.Model):
    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="academic_lesson_notes",
    )

    lesson = models.ForeignKey(
        AcademicLesson,
        on_delete=models.CASCADE,
        related_name="student_notes",
    )

    content = models.TextField(max_length=10000)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]
        indexes = [
            models.Index(
                fields=["student", "lesson"],
                name="acad_note_student_lesson_idx",
            ),
        ]
        verbose_name = "Academic Lesson Note"
        verbose_name_plural = "Academic Lesson Notes"

    def __str__(self):
        return f"{self.student} - {self.lesson.title}"



# ============================================================
# DEDICATED ACADEMIC TERM PRACTICAL LABORATORY
# ============================================================

class TermPracticalLab(models.Model):

    term = models.OneToOneField(
        AcademicTerm,
        on_delete=models.CASCADE,
        related_name="practical_lab",
    )

    title = models.CharField(
        max_length=255,
        blank=True,
    )

    description = models.TextField(
        blank=True,
    )

    cover_image = models.ImageField(
        upload_to="academy/practical_labs/",
        null=True,
        blank=True,
    )

    is_published = models.BooleanField(
        default=True,
    )

    configuration = models.JSONField(
        default=dict,
        blank=True,
        help_text=(
            "General laboratory settings, appearance "
            "and available laboratory features."
        ),
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        verbose_name = "Term Practical Laboratory"

        verbose_name_plural = (
            "Term Practical Laboratories"
        )

        ordering = [
            "term__level__order",
            "term__term_number",
        ]

    def __str__(self):
        return (
            self.title
            or f"{self.term.level.name} - "
               f"{self.term.name} Laboratory"
        )

    @property
    def display_title(self):
        return (
            self.title
            or f"{self.term.level.name} "
               f"{self.term.name} Laboratory"
        )

    @property
    def level(self):
        return self.term.level

    @property
    def curriculum(self):
        return self.term.curriculum

    @property
    def exercises(self):
        return LabExercise.objects.filter(
            lesson__module__subject__term=self.term,
            lesson__module__is_published=True,
            lesson__is_published=True,
            is_published=True,
            environment__is_active=True,
        ).select_related(
            "lesson",
            "lesson__module",
            "lesson__module__subject",
            "environment",
        ).order_by(
            "lesson__module__subject__order",
            "lesson__module__order",
            "lesson__order",
            "order",
            "id",
        )

    @property
    def total_exercises(self):
        return self.exercises.count()

    @property
    def total_lessons(self):
        return self.exercises.values(
            "lesson_id"
        ).distinct().count()






from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q


class TermPracticalExam(models.Model):
    """
    One practical examination definition for an existing
    end-of-term AcademicAssessment.
    """

    assessment = models.OneToOneField(
        "AcademicAssessment",
        on_delete=models.PROTECT,
        related_name="term_practical_exam",
    )

    engine = models.CharField(
        max_length=100,
        default="term_practical",
    )

    configuration = models.JSONField(
        default=dict,
        blank=True,
    )

    instructions = models.TextField(blank=True)

    is_published = models.BooleanField(default=False)

    version = models.PositiveIntegerField(default=1)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def clean(self):
        super().clean()

        if self.assessment_id:
            if self.assessment.scope != "TERM":
                raise ValidationError(
                    "Practical term exams must link to a TERM assessment."
                )

        if self.pk and self.is_published:
            tasks = self.tasks.all()

            if not tasks.exists():
                raise ValidationError(
                    "A published practical exam requires tasks."
                )

            total = sum(task.max_marks for task in tasks)

            if total != 50:
                raise ValidationError(
                    f"Practical tasks must total 50 marks; found {total}."
                )

    def __str__(self):
        return f"Practical: {self.assessment.title}"


class PracticalExamTask(models.Model):
    exam = models.ForeignKey(
        TermPracticalExam,
        on_delete=models.CASCADE,
        related_name="tasks",
    )

    title = models.CharField(max_length=255)
    instructions = models.TextField()

    order = models.PositiveIntegerField(default=1)

    max_marks = models.PositiveIntegerField()

    engine = models.CharField(max_length=100)

    configuration = models.JSONField(
        default=dict,
        blank=True,
    )

    expected_outcome = models.JSONField(
        default=dict,
        blank=True,
    )

    lessons = models.ManyToManyField(
        "AcademicLesson",
        related_name="practical_exam_tasks",
        blank=True,
    )

    class Meta:
        ordering = ["order", "pk"]
        constraints = [
            models.UniqueConstraint(
                fields=["exam", "order"],
                name="unique_practical_exam_task_order",
            ),
            models.CheckConstraint(
                condition=Q(max_marks__gt=0),
                name="practical_exam_task_positive_marks",
            ),
        ]

    def clean(self):
        super().clean()

        if self.exam_id and self.pk:
            for lesson in self.lessons.select_related(
                "module__subject"
            ):
                if (
                    lesson.module.subject.term_id
                    != self.exam.assessment.subject.term_id
                ):
                    raise ValidationError(
                        "Task lessons must belong to the examination term."
                    )


class PracticalExamSession(models.Model):
    class Status(models.TextChoices):
        IN_PROGRESS = "IN_PROGRESS", "In Progress"
        SUBMITTED = "SUBMITTED", "Submitted"
        GRADED = "GRADED", "Graded"

    attempt = models.OneToOneField(
        "AcademicAssessmentAttempt",
        on_delete=models.PROTECT,
        related_name="practical_exam_session",
    )

    exam = models.ForeignKey(
        TermPracticalExam,
        on_delete=models.PROTECT,
        related_name="sessions",
    )

    exam_version = models.PositiveIntegerField()

    # Frozen task definitions and rubrics at attempt start.
    task_snapshot = models.JSONField(default=list)

    workspace_state = models.JSONField(default=dict)

    grading_evidence = models.JSONField(default=dict)

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.IN_PROGRESS,
    )

    raw_score = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        null=True,
        blank=True,
    )

    started_at = models.DateTimeField(auto_now_add=True)
    submitted_at = models.DateTimeField(null=True, blank=True)
    graded_at = models.DateTimeField(null=True, blank=True)

    def clean(self):
        super().clean()

        if self.attempt_id and self.exam_id:
            if self.attempt.assessment_id != self.exam.assessment_id:
                raise ValidationError(
                    "Session attempt and practical exam must use "
                    "the same academic assessment."
                )

    def __str__(self):
        return f"Practical session for attempt {self.attempt_id}"


# Academy admission model registration
from .admission_models import (StudentIdentitySequence, StudentIdentity, ApplicantProfile, AdmissionPolicy, AdmissionApplication, AdmissionStatusHistory)

from .entrance_models import EntranceExamination, EntranceExamAttempt

from .admission_pricing_models import AcademyFormPrice, AcademyAdmissionQuote

from .admission_billing_models import AcademyInvoice, AcademyPaymentTransaction

from .professional_admission_models import LearningPathwayPreference, ProfessionalAdmissionPolicy, ProfessionalAdmissionApplication, ProfessionalAdmissionHistory

from .professional_exam_models import ProfessionalEntranceExam, ProfessionalEntranceAttempt

from .professional_billing_models import ProfessionalPrice, ProfessionalQuote, ProfessionalInvoice

from .professional_payment_models import ProfessionalPaymentTransaction

from .professional_assessment_models import ProfessionalAssessment, ProfessionalAssessmentAttempt

from .professional_completion_models import ProfessionalCompletionPolicy, ProfessionalCompletionResult

from .institutional_document_models import InstitutionalDocument, InstitutionalDocumentSequence

from .institutional_authorization_models import InstitutionalDocumentAuthorization

from .academy_settlement_models import AcademySettlementEvidence

from .admission_welcome_models import AdmissionWelcomeDelivery

# PROFESSIONAL_TEACHING_MODELS_V1

class ProfessionalLessonObjective(models.Model):

    lesson = models.ForeignKey(
        Lesson,
        on_delete=models.CASCADE,
        related_name="objectives",
    )

    title = models.CharField(max_length=255)

    description = models.TextField(blank=True)

    order = models.PositiveIntegerField(default=1)

    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["order", "id"]

    def __str__(self):
        return f"{self.lesson.title} - {self.title}"

class ProfessionalLessonSection(models.Model):

    class SectionType(models.TextChoices):
        TEXT = "TEXT", "Text"
        IMAGE = "IMAGE", "Image"
        VIDEO = "VIDEO", "Video"
        CODE = "CODE", "Code Example"
        EMBED = "EMBED", "Embedded Content"
        CALLOUT = "CALLOUT", "Important Note"
        FILE = "FILE", "File"
        ANIMATION = "ANIMATION", "Educational Animation"
        INTERACTIVE = "INTERACTIVE", "Interactive Demonstration"
        MODEL_3D = "MODEL_3D", "Interactive 3D Model"
        COMPARISON = "COMPARISON", "Visual Comparison"
        EXAMPLE = "EXAMPLE", "Worked Example"
        KNOWLEDGE_CHECK = "KNOWLEDGE_CHECK", "Knowledge Check"
        SUMMARY = "SUMMARY", "Lesson Summary"

    lesson = models.ForeignKey(
        Lesson,
        on_delete=models.CASCADE,
        related_name="sections",
    )

    title = models.CharField(max_length=255, blank=True)

    section_type = models.CharField(
        max_length=20,
        choices=SectionType.choices,
        default=SectionType.TEXT,
    )

    content = models.TextField(blank=True)

    # Additional display configuration, e.g. language for code,
    # image caption, or embed presentation options.
    configuration = models.JSONField(default=dict, blank=True)

    file = models.FileField(
        upload_to="professional/lesson_sections/",
        null=True,
        blank=True,
    )

    external_url = models.URLField(blank=True)

    order = models.PositiveIntegerField(default=1)

    is_published = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["order", "id"]

    def __str__(self):
        return f"{self.lesson.title} - {self.title or self.get_section_type_display()}"
    def clean(self):
        super().clean()

        from learning.services.teaching_validation import (
        validate_teaching_configuration,
    )

        validate_teaching_configuration(
        self.section_type,
        self.configuration,
    )

class ProfessionalLessonResource(models.Model):
    RESOURCE_TYPES = [
        ("document", "Document"),
        ("image", "Image"),
        ("video", "Video"),
        ("audio", "Audio"),
        ("link", "External Link"),
        ("other", "Other"),
    ]

    lesson = models.ForeignKey(
        "Lesson",
        on_delete=models.CASCADE,
        related_name="resources"
    )

    title = models.CharField(max_length=255)
    description = models.TextField(blank=True)

    resource_type = models.CharField(
        max_length=20,
        choices=RESOURCE_TYPES,
        default="document"
    )

    file = models.FileField(
        upload_to="professional/lesson_resources/",
        null=True,
        blank=True
    )

    external_url = models.URLField(blank=True)

    order = models.PositiveIntegerField(default=0)

    is_downloadable = models.BooleanField(default=True)
    is_published = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["order", "id"]

    def __str__(self):
        return self.title


# FTA_PROFESSIONAL_PROJECT_MODELS_V1
from .professional_project_models import (
    ProfessionalProject,
    ProfessionalProjectCriterion,
    ProfessionalProjectSubmission,
    ProfessionalProjectAttachment,
    ProfessionalProjectReview,
)


# FTA_PROFESSIONAL_READING_MODELS_V1

from .professional_reading_models import (
    ProfessionalReadingEvidence,
)

from .professional_note_models import ProfessionalStudentNote


# FTA_PROFESSIONAL_COMMUNITY_V1
from .professional_community_models import (
    ProfessionalDiscussion,
    ProfessionalDiscussionReply,
    ProfessionalLessonReview,
    ProfessionalAnnouncement,
)


# FTA_PROFESSIONAL_ACTIVITY_MODELS_V1
from .professional_activity_models import (
    ProfessionalLabExercise,
    ProfessionalLabSession,
    ProfessionalLiveSession,
    ProfessionalLiveParticipant,
    ProfessionalLiveChatMessage,
)


# FTA_PROFESSIONAL_FACULTY_V1
from .professional_faculty_models import (
    ProfessionalTeachingAssignment,
)


# FTA_OFFICIAL_TERM_APPOINTMENT_V1

class AcademicTermAppointment(models.Model):

    level = models.ForeignKey(
        AcademicLevel,
        on_delete=models.PROTECT,
        related_name="term_teacher_appointments",
        verbose_name="Form",
    )

    term_number = models.PositiveSmallIntegerField(
        choices=[
            (1, "Term 1"),
            (2, "Term 2"),
            (3, "Term 3"),
        ],
        verbose_name="Term",
    )

    teacher = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="official_term_appointments",
        limit_choices_to={
            "role": "TEACHER",
            "is_active": True,
        },
    )

    assigned_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="created_term_appointments",
    )

    assigned_at = models.DateTimeField(
        auto_now_add=True,
    )

    is_active = models.BooleanField(default=True)

    ended_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    class Meta:
        verbose_name = "Academic term appointment"
        verbose_name_plural = "Academic term appointments"

        ordering = [
            "level__order",
            "term_number",
            "-assigned_at",
        ]

        constraints = [
            models.UniqueConstraint(
                fields=["level", "term_number"],
                condition=models.Q(is_active=True),
                name="fta_one_active_teacher_per_term",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    term_number__in=[1, 2, 3]
                ),
                name="fta_valid_appointment_term",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(
                        is_active=True,
                        ended_at__isnull=True,
                    )
                    | models.Q(
                        is_active=False,
                        ended_at__isnull=False,
                    )
                ),
                name="fta_valid_appointment_end",
            ),
        ]

    def clean(self):
        from django.core.exceptions import ValidationError

        super().clean()

        if self.teacher_id and self.is_active:
            if (
                self.teacher.role != "TEACHER"
                or not self.teacher.is_active
            ):
                raise ValidationError({
                    "teacher": "Select an active teacher."
                })

        if self.level_id and self.term_number:
            if not AcademicTerm.objects.filter(
                level_id=self.level_id,
                term_number=self.term_number,
            ).exists():
                raise ValidationError({
                    "term_number":
                        "This term does not exist for the selected Form."
                })

        if self.is_active and self.level_id:
            conflict = type(self).objects.filter(
                level_id=self.level_id,
                term_number=self.term_number,
                is_active=True,
            ).exclude(pk=self.pk)

            if conflict.exists():
                raise ValidationError(
                    "This Form and Term already has an active teacher."
                )


        # FTA_TEACHING_AUTHORIZATION_ACADEMIC_V1
        from learning.services.faculty_teaching_authorization import (
            validate_teaching_appointment,
        )

        validate_teaching_appointment(
            self,
            "ACADEMIC",
        )

    def save(self, *args, **kwargs):

        from learning.services.faculty_teaching_authorization import (
            validate_teaching_appointment,
        )

        validate_teaching_appointment(
            self,
            "ACADEMIC",
        )

        return super().save(*args, **kwargs)


    def __str__(self):
        return (
            f"{self.level.name} - "
            f"Term {self.term_number} - "
            f"{self.teacher}"
        )

# FTA_RECRUITMENT_MODELS
from .recruitment_models import TeacherApplication, RecruitmentEvent


# FTA_OFFICIAL_TIMETABLE_V1
from .official_timetable_models import OfficialTimetableEntry


# FTA_TIMETABLE_OCCURRENCE_V1
from .timetable_occurrence_models import OfficialTimetableOccurrence


# FTA_AUTOMATIC_TIMETABLE_GENERATION_V1
from learning import official_timetable_signals


# FTA_FACULTY_ASSESSMENT_MODELS_V1
from .faculty_assessment_models import (
    FacultyAssessment,
    FacultyAssessmentQuestion,
    FacultyAssessmentAssignment,
    FacultyAssessmentAttempt,
)


# FTA_RECRUITMENT_NOTIFICATION_MODEL_V1
from .recruitment_notification_models import RecruitmentNotification
