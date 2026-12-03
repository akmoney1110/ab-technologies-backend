import uuid
from django.conf import settings
from django.db import models
from django.core.validators import MinValueValidator, MaxValueValidator

class LearningPathwayPreference(models.Model):
    class Division(models.TextChoices):
        ACADEMY = 'ACADEMY', 'Academy'
        PROFESSIONAL = 'PROFESSIONAL', 'Professional Courses'
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='learning_pathway_preference')
    division = models.CharField(max_length=16, choices=Division.choices)
    updated_at = models.DateTimeField(auto_now=True)

class ProfessionalAdmissionPolicy(models.Model):
    course = models.OneToOneField('learning.Course', on_delete=models.PROTECT, related_name='professional_admission_policy')
    organization = models.ForeignKey('organizations.Organization', on_delete=models.PROTECT)
    prerequisites = models.TextField()
    passing_score = models.PositiveSmallIntegerField(default=60, validators=[MinValueValidator(1), MaxValueValidator(100)])
    is_open = models.BooleanField(default=False)
    class Meta:
        constraints = [models.CheckConstraint(condition=models.Q(passing_score__gte=1, passing_score__lte=100), name='professional_policy_score_range')]

class ProfessionalAdmissionApplication(models.Model):
    class Status(models.TextChoices):
        EXAM_REQUIRED = 'EXAM_REQUIRED', 'Entrance examination required'
        EXAM_FAILED = 'EXAM_FAILED', 'Entrance examination failed'
        QUALIFIED = 'QUALIFIED', 'Qualified'
        PAYMENT_REQUIRED = 'PAYMENT_REQUIRED', 'Payment required'
        ENROLLED = 'ENROLLED', 'Enrolled'
        CANCELLED = 'CANCELLED', 'Cancelled'
    reference = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    applicant = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='professional_applications')
    policy = models.ForeignKey(ProfessionalAdmissionPolicy, on_delete=models.PROTECT, related_name='applications')
    status = models.CharField(max_length=24, choices=Status.choices, default=Status.EXAM_REQUIRED)
    prerequisites_snapshot = models.TextField()
    passing_score = models.PositiveSmallIntegerField()
    enrollment = models.OneToOneField('learning.Enrollment', null=True, blank=True, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=['applicant','policy'], condition=~models.Q(status='CANCELLED'), name='unique_current_professional_application'), models.CheckConstraint(condition=models.Q(passing_score__gte=1, passing_score__lte=100), name='professional_application_score_range'), models.CheckConstraint(condition=(models.Q(status='ENROLLED', enrollment__isnull=False)|(~models.Q(status='ENROLLED') & models.Q(enrollment__isnull=True))), name='professional_application_enrollment_state')]

class ProfessionalAdmissionHistory(models.Model):
    application = models.ForeignKey(ProfessionalAdmissionApplication, on_delete=models.PROTECT, related_name='history')
    previous_status = models.CharField(max_length=24, blank=True)
    new_status = models.CharField(max_length=24)
    reason = models.CharField(max_length=200)
    created_at = models.DateTimeField(auto_now_add=True)
