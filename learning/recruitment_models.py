import uuid
from django.db import models
from django.conf import settings

class TeacherApplication(models.Model):
    reference = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    email = models.EmailField(unique=True)
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)
    phone = models.CharField(max_length=30)
    country = models.CharField(max_length=100)
    expertise = models.TextField()
    qualifications = models.TextField()
    experience = models.TextField()
    division = models.CharField(max_length=20, choices=[('FORMS','Forms'),('PROFESSIONAL','Professional'),('BOTH','Both')])
    # FTA_RECRUITMENT_PREFERENCES_V1
    teaching_preferences = models.JSONField(
        default=list,
        blank=True,
    )

    password_hash = models.CharField(max_length=256, blank=True)
    cv = models.BinaryField(editable=False)
    status = models.CharField(max_length=20, default='UNVERIFIED', choices=[(x,x) for x in (
        'UNVERIFIED',
        'PENDING',
        'SHORTLISTED',
        'ASSESSMENT',
        'QUALIFIED',
        'NOT_QUALIFIED',
        'INTERVIEW',
        'APPROVED',
        'REJECTED'
    )])
    verified_at = models.DateTimeField(null=True, blank=True)
    otp_hash = models.CharField(max_length=256, blank=True)
    otp_sent = models.DateTimeField(null=True, blank=True)
    otp_attempts = models.PositiveSmallIntegerField(default=0)
    interview_at = models.DateTimeField(null=True, blank=True)
    decision = models.TextField(blank=True)
    teacher = models.OneToOneField(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name='recruitment_application')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

class RecruitmentEvent(models.Model):
    application = models.ForeignKey(TeacherApplication,on_delete=models.PROTECT)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT)
    status = models.CharField(max_length=20)
    note = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
