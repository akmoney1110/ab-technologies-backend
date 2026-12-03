from django.db import models

class ProfessionalCompletionPolicy(models.Model):
    course = models.OneToOneField('learning.Course', on_delete=models.PROTECT)
    continuous = models.ManyToManyField('learning.ProfessionalAssessment', related_name='+')
    final = models.ForeignKey('learning.ProfessionalAssessment', on_delete=models.PROTECT, related_name='+')
    continuous_weight = models.PositiveSmallIntegerField(default=40)
    passing_score = models.PositiveSmallIntegerField(default=60)
    final_minimum = models.PositiveSmallIntegerField(default=60)
    is_active = models.BooleanField(default=False)

class ProfessionalCompletionResult(models.Model):
    enrollment = models.OneToOneField('learning.Enrollment', on_delete=models.PROTECT)
    evidence = models.JSONField()
    score = models.DecimalField(max_digits=5, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)
