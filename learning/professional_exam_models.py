import uuid
from django.db import models

class ProfessionalEntranceExam(models.Model):
    policy = models.ForeignKey('learning.ProfessionalAdmissionPolicy', on_delete=models.PROTECT)
    version = models.PositiveIntegerField(default=1)
    duration_minutes = models.PositiveIntegerField(default=60)
    tasks = models.JSONField(default=list)
    is_published = models.BooleanField(default=False)
    class Meta:
        constraints = [models.UniqueConstraint(fields=['policy','version'], name='professional_exam_version_unique')]

class ProfessionalEntranceAttempt(models.Model):
    reference = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    application = models.ForeignKey('learning.ProfessionalAdmissionApplication', on_delete=models.PROTECT)
    exam = models.ForeignKey(ProfessionalEntranceExam, on_delete=models.PROTECT)
    snapshot = models.JSONField()
    started_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    finished_at = models.DateTimeField(null=True)
    score = models.PositiveSmallIntegerField(null=True)
    answers = models.JSONField(default=dict)
    feedback = models.JSONField(default=dict)
    status = models.CharField(max_length=16, default='ACTIVE')
    class Meta:
        constraints = [models.UniqueConstraint(fields=['application'], condition=models.Q(status='ACTIVE'), name='professional_active_attempt_unique')]
