from django.db import models


class AcademySettlementEvidence(models.Model):

    payment = models.OneToOneField(
        'learning.AcademyPaymentTransaction',
        on_delete=models.PROTECT,
        related_name='settlement_evidence',
    )

    provider = models.CharField(max_length=20)

    environment = models.CharField(max_length=10)

    checkout_reference = models.CharField(max_length=255)

    provider_reference = models.CharField(max_length=255)

    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
    )

    currency = models.CharField(max_length=3)

    evidence = models.JSONField(
        default=dict,
        editable=False,
    )

    confirmed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(environment='LIVE'),
                name='academy_evidence_live_only',
            ),
            models.CheckConstraint(
                condition=models.Q(amount__gt=0),
                name='academy_evidence_positive_amount',
            ),
            models.CheckConstraint(
                condition=models.Q(
                    provider__in=['PAYSTACK', 'FLUTTERWAVE']
                ),
                name='academy_evidence_valid_provider',
            ),
            models.CheckConstraint(
                condition=models.Q(currency__in=['NGN', 'USD']),
                name='academy_evidence_valid_currency',
            ),
            models.UniqueConstraint(
                fields=['provider', 'provider_reference'],
                name='academy_evidence_unique_provider_ref',
            ),
        ]
