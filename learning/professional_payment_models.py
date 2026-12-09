import uuid
from django.db import models
from django.db.models import Q

class ProfessionalPaymentTransaction(models.Model):
    reference = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    invoice = models.ForeignKey('learning.ProfessionalInvoice', on_delete=models.PROTECT, related_name='transactions')
    provider = models.CharField(max_length=16, choices=[(x,x) for x in ('PAYSTACK','FLUTTERWAVE')])
    provider_reference = models.CharField(max_length=128, null=True, blank=True)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    currency = models.CharField(max_length=3)
    status = models.CharField(max_length=16, default='PENDING', choices=[(x,x) for x in ('PENDING','VERIFIED','FAILED','REVIEW')])
    created_at = models.DateTimeField(auto_now_add=True)
    verified_at = models.DateTimeField(null=True, blank=True)

    # FTA_PROFESSIONAL_PAYMENT_ENVIRONMENT_V1

    environment = models.CharField(
        max_length=16,
        choices=[
            ("LEGACY", "Historical"),
            ("TEST", "Development"),
            ("LIVE", "Production"),
        ],
        default="LEGACY",
        db_index=True,
    )

    checkout_reference = models.CharField(
        max_length=128,
        unique=True,
        null=True,
        blank=True,
        editable=False,
    )

    checkout_url = models.URLField(
        max_length=1000,
        blank=True,
    )

    settlement_evidence = models.JSONField(
        default=dict,
        blank=True,
        editable=False,
    )

    settlement_digest = models.CharField(
        max_length=64,
        blank=True,
        editable=False,
    )

    class Meta:
        constraints = [models.CheckConstraint(condition=Q(amount__gt=0),name='pro_payment_positive'),models.CheckConstraint(condition=Q(currency__in=['NGN','USD']),name='pro_payment_currency'),models.CheckConstraint(condition=Q(provider__in=['PAYSTACK','FLUTTERWAVE']),name='pro_payment_provider'),models.UniqueConstraint(fields=['provider','provider_reference'],name='pro_payment_external_unique'),models.UniqueConstraint(fields=['invoice'],condition=Q(status__in=['PENDING','REVIEW','VERIFIED']),name='pro_payment_unresolved_unique')]
