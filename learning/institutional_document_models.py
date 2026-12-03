import uuid
import secrets
from django.conf import settings
from django.db import models


def verification_token():
    return secrets.token_urlsafe(32)


class InstitutionalDocument(models.Model):
    class Kind(models.TextChoices):
        OFFER = 'OFR', 'Admission offer'
        CONFIRMATION = 'ADM', 'Admission confirmation'
        ID_CARD = 'IDC', 'Student identity card'
        RECEIPT = 'RCT', 'Payment receipt'
    reference = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    number = models.CharField(max_length=64, unique=True, editable=False)
    verification_code = models.CharField(max_length=64, default=verification_token, unique=True, editable=False)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    academy_application = models.ForeignKey('learning.AdmissionApplication', null=True, blank=True, on_delete=models.PROTECT)
    professional_application = models.ForeignKey('learning.ProfessionalAdmissionApplication', null=True, blank=True, on_delete=models.PROTECT)
    kind = models.CharField(max_length=3, choices=Kind.choices)
    academy_payment = models.OneToOneField(
        'learning.AcademyPaymentTransaction',
        null=True,
        blank=True,
        editable=False,
        on_delete=models.PROTECT,
        related_name='institutional_receipt',
    )
    snapshot = models.JSONField(default=dict, editable=False)
    issued_at = models.DateTimeField(auto_now_add=True)
    revoked_at = models.DateTimeField(null=True, blank=True)
    revocation_reason = models.TextField(blank=True)
    class Meta:
        constraints = [
            models.CheckConstraint(condition=(models.Q(academy_application__isnull=False, professional_application__isnull=True) | models.Q(academy_application__isnull=True, professional_application__isnull=False)), name='institutional_doc_one_application'),
            models.CheckConstraint(condition=models.Q(kind__in=['OFR','ADM','IDC','RCT']), name='institutional_doc_valid_kind'),
            models.CheckConstraint(
                condition=(
                    models.Q(academy_payment__isnull=True)
                    | models.Q(
                        kind='RCT',
                        academy_application__isnull=False,
                        professional_application__isnull=True,
                    )
                ),
                name='institutional_doc_academy_payment_kind',
            ),

        ]


class InstitutionalDocumentSequence(models.Model):
    year = models.PositiveIntegerField()
    kind = models.CharField(max_length=3, choices=InstitutionalDocument.Kind.choices)
    last_number = models.PositiveBigIntegerField(default=0)
    class Meta:
        constraints = [models.UniqueConstraint(fields=['year','kind'], name='institutional_doc_sequence_unique')]
