from django.conf import settings
from django.db import models
from django.core.validators import MinValueValidator, MaxValueValidator
import uuid

class StudentIdentitySequence(models.Model):
    year = models.PositiveIntegerField(unique=True)
    last_number = models.PositiveBigIntegerField(default=0)

class StudentIdentity(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='academy_identity')
    number = models.CharField(max_length=32, unique=True, editable=False)
    issued_at = models.DateTimeField(auto_now_add=True)
    reason = models.CharField(max_length=32, editable=False)

class ApplicantProfile(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="academy_applicant",
    )

    # Personal information
    country = models.CharField(max_length=2)

    nationality = models.CharField(
        max_length=2,
        blank=True,
    )

    date_of_birth = models.DateField(
        null=True,
        blank=True,
    )

    gender = models.CharField(
        max_length=40,
        blank=True,
        default="",
    )

    # Residential address
    address_line = models.CharField(
        max_length=200,
        blank=True,
        default="",
    )

    city = models.CharField(
        max_length=100,
        blank=True,
        default="",
    )

    state_province = models.CharField(
        max_length=100,
        blank=True,
        default="",
    )

    postal_code = models.CharField(
        max_length=20,
        blank=True,
        default="",
    )

    # Educational background
    education = models.CharField(
        max_length=150,
        blank=True,
        default="",
    )

    technology_experience = models.CharField(
        max_length=500,
        blank=True,
        default="",
    )

    # Emergency contact
    emergency_name = models.CharField(
        max_length=150,
        blank=True,
        default="",
    )

    emergency_relationship = models.CharField(
        max_length=80,
        blank=True,
        default="",
    )

    emergency_phone = models.CharField(
        max_length=40,
        blank=True,
        default="",
    )

    # Record management
    updated_at = models.DateTimeField(
        auto_now=True,
    )

class AdmissionPolicy(models.Model):
    level = models.OneToOneField('learning.AcademicLevel', on_delete=models.PROTECT, related_name='admission_policy')
    entrance_required = models.BooleanField(default=True)
    free_self_paced = models.BooleanField(default=False)
    passing_score = models.PositiveSmallIntegerField(default=60, validators=[MinValueValidator(1), MaxValueValidator(100)])
    is_open = models.BooleanField(default=False)

class AdmissionApplication(models.Model):
    class Status(models.TextChoices):
        DRAFT = 'DRAFT', 'Draft'
        EXAM_REQUIRED = 'EXAM_REQUIRED', 'Entrance examination required'
        EXAM_FAILED = 'EXAM_FAILED', 'Entrance examination failed'
        QUALIFIED = 'QUALIFIED', 'Qualified'
        PAYMENT_REQUIRED = 'PAYMENT_REQUIRED', 'Payment required'
        ENROLLED = 'ENROLLED', 'Enrolled'
        CANCELLED = 'CANCELLED', 'Cancelled'
    reference = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    applicant = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='academy_applications')
    organization = models.ForeignKey('organizations.Organization', on_delete=models.PROTECT)
    level = models.ForeignKey('learning.AcademicLevel', on_delete=models.PROTECT)
    curriculum = models.ForeignKey('learning.CurriculumVersion', on_delete=models.PROTECT)
    learning_mode = models.CharField(max_length=20, choices=[('SELF_PACED','Self-paced'),('LIVE_TEACHER','Live teacher')])
    status = models.CharField(max_length=24, choices=Status.choices, default=Status.DRAFT)
    entrance_required = models.BooleanField(default=True)
    academic_year = models.ForeignKey(
    "learning.AcademicYear",
    on_delete=models.PROTECT,
    null=True,
    blank=True,
    related_name="admission_applications",
)
    free_enrollment = models.BooleanField(default=False)
    passing_score = models.PositiveSmallIntegerField(default=60)
    enrollment = models.OneToOneField('learning.AcademicEnrollment', null=True, blank=True, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=['applicant','organization','level'], condition=models.Q(status__in=['DRAFT','EXAM_REQUIRED','EXAM_FAILED','QUALIFIED','PAYMENT_REQUIRED']), name='unique_open_academy_application')]

class AdmissionStatusHistory(models.Model):
    application = models.ForeignKey(AdmissionApplication, on_delete=models.PROTECT, related_name='history')
    previous_status = models.CharField(max_length=24, blank=True)
    new_status = models.CharField(max_length=24)
    reason = models.CharField(max_length=200)
    created_at = models.DateTimeField(auto_now_add=True)
