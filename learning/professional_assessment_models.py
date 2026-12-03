import uuid
from django.db import models

class ProfessionalAssessment(models.Model):
    course = models.ForeignKey('learning.Course', on_delete=models.PROTECT)
    title = models.CharField(max_length=200)
    version = models.PositiveIntegerField(default=1)
    duration_minutes = models.PositiveIntegerField(default=60)
    passing_score = models.PositiveSmallIntegerField(default=60)
    questions = models.JSONField(default=list)
    is_published = models.BooleanField(default=False)
    class Meta:
        constraints = [models.UniqueConstraint(fields=['course','title','version'],name='pro_assessment_version_unique'),models.CheckConstraint(condition=models.Q(passing_score__gte=1,passing_score__lte=100,duration_minutes__gte=1,duration_minutes__lte=240),name='pro_assessment_limits')]

class ProfessionalAssessmentAttempt(models.Model):
    reference = models.UUIDField(default=uuid.uuid4,unique=True,editable=False)
    enrollment = models.ForeignKey('learning.Enrollment',on_delete=models.PROTECT)
    assessment = models.ForeignKey(ProfessionalAssessment,on_delete=models.PROTECT)
    snapshot = models.JSONField()
    expires_at = models.DateTimeField()
    started_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True)
    score = models.PositiveSmallIntegerField(null=True)
    status = models.CharField(max_length=16,default='ACTIVE')
    class Meta:
        constraints = [models.UniqueConstraint(fields=['enrollment','assessment'],condition=models.Q(status='ACTIVE'),name='pro_assessment_active_unique')]
