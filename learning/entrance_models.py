from django.db import models
from learning.admission_models import AdmissionApplication, AdmissionPolicy

class EntranceExamination(models.Model):
    policy = models.ForeignKey(AdmissionPolicy,on_delete=models.PROTECT)
    version = models.PositiveIntegerField(default=1)
    duration_minutes = models.PositiveIntegerField(default=60)
    published = models.BooleanField(default=False)
    tasks = models.JSONField(default=list) # private authored rubric, never serialized directly
    class Meta:
        constraints=[models.UniqueConstraint(fields=['policy','version'],name='unique_entrance_version')]

class EntranceExamAttempt(models.Model):
    application=models.ForeignKey(AdmissionApplication,on_delete=models.PROTECT,related_name='entrance_attempts')
    exam=models.ForeignKey(EntranceExamination,on_delete=models.PROTECT)
    snapshot=models.JSONField()
    answers=models.JSONField(default=dict)
    passing_score=models.PositiveSmallIntegerField()
    started_at=models.DateTimeField(auto_now_add=True)
    expires_at=models.DateTimeField()
    finished_at=models.DateTimeField(null=True)
    score=models.PositiveSmallIntegerField(null=True)
    passed=models.BooleanField(default=False)
    class Meta:
        constraints=[models.UniqueConstraint(fields=['application'],condition=models.Q(finished_at__isnull=True),name='unique_active_entrance_attempt')]
