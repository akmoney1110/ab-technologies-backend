from django.conf import settings
from django.db import models

class InstitutionalDocumentAuthorization(models.Model):
    document = models.OneToOneField('learning.InstitutionalDocument', on_delete=models.PROTECT, related_name='official_authorization')
    approved_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    approved_at = models.DateTimeField(auto_now_add=True)
    fingerprint = models.CharField(max_length=64, editable=False)
