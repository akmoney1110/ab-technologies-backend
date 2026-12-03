from django.db import models

class AdmissionWelcomeDelivery(models.Model):
    application = models.OneToOneField('learning.AdmissionApplication', on_delete=models.PROTECT)
    state = models.CharField(max_length=16, default='PENDING', db_index=True)
    attempts = models.PositiveIntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)
    provider_id = models.CharField(max_length=128, blank=True)
    error = models.CharField(max_length=200, blank=True)
