from django.conf import settings
from django.db import models

class AccountPreferences(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    idle_seconds = models.PositiveIntegerField(default=900)
    preferences = models.JSONField(default=dict, blank=True)
    photo = models.BinaryField(null=True, editable=False)

class AccountChallenge(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    action = models.CharField(max_length=20)
    target = models.EmailField(blank=True)
    stamp = models.CharField(max_length=64)
    old_hash = models.CharField(max_length=128)
    new_hash = models.CharField(max_length=128, blank=True)
    expires = models.DateTimeField()
    attempts = models.PositiveIntegerField(default=0)
    sent = models.BooleanField(default=False)

class AccountAudit(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name='+')
    action = models.CharField(max_length=40)
    details = models.JSONField(default=dict)
    created = models.DateTimeField(auto_now_add=True)
