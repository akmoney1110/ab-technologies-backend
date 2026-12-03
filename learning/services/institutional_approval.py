"""Internal approval only; never releases a signed PDF."""
import hmac
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import transaction
from learning.models import InstitutionalDocument, InstitutionalDocumentAuthorization, StudentIdentity
from .institutional_authorization import document_fingerprint
from .institutional_offers import issue_offer
from .institutional_confirmations import issue_confirmation
from .institutional_identity_cards import issue_identity_card

@transaction.atomic
def approve_document(*, director, reference):
    if getattr(settings, 'ACADEMY_DOCUMENT_APPROVAL_ENABLED', False) is not True:
        raise ValidationError('Approval disabled.')
    ids = getattr(settings, 'ACADEMY_DOCUMENT_DIRECTOR_USER_IDS', ())
    actor = get_user_model().objects.select_for_update().filter(pk=getattr(director,'pk',None),is_active=True,is_superuser=True).first()
    if not actor or actor.pk not in ids:
        raise ValidationError('Director authorization required.')
    doc = InstitutionalDocument.objects.select_for_update().filter(reference=reference,revoked_at__isnull=True).first()
    if not doc or doc.kind not in ('OFR','ADM','IDC','RCT'):
        raise ValidationError('Unsupported or unavailable document.')
    app = doc.academy_application or doc.professional_application
    division = 'ACADEMY' if doc.academy_application_id else 'PROFESSIONAL'
    if not app or app.applicant_id != doc.owner_id or actor.pk == doc.owner_id:
        raise ValidationError('Invalid ownership or self approval.')
    owner = get_user_model().objects.select_for_update().get(pk=doc.owner_id)
    if doc.kind == 'RCT':
        from .institutional_receipts import issue_receipt
        from .academy_settlement_evidence import (
            require_settlement_evidence,
        )

        if division != 'ACADEMY' or not doc.academy_payment_id:
            raise ValidationError('Receipt payment unavailable.')

        payment = doc.academy_payment
        evidence = require_settlement_evidence(payment)

        eligible = issue_receipt(
            user=owner,
            division=division,
            reference=payment.reference,
        )

        if eligible.pk != doc.pk:
            raise ValidationError('Receipt eligibility mismatch.')

        snapshot = doc.snapshot

        expected = {
            'schema_version': 1,
            'division': 'ACADEMY',
            'document_type': 'PAYMENT_RECEIPT',
            'application_reference': str(app.reference),
            'payment_reference': str(payment.reference),
            'invoice_reference': str(payment.invoice.reference),
            'settlement_evidence_id': evidence.pk,
            'provider_reference': payment.provider_reference,
            'provider': payment.provider,
            'environment': 'LIVE',
            'payment_status': 'VERIFIED',
            'currency': payment.currency,
            'amount': str(payment.amount),
            'verified_at': payment.verified_at.isoformat(),
            'payment_plan': payment.invoice.plan,
            'installment': payment.invoice.installment,
            'signatory_role': 'Director',
        }

        if not isinstance(snapshot, dict) or any(
            snapshot.get(key) != value
            for key, value in expected.items()
        ):
            raise ValidationError('Receipt snapshot mismatch.')

        digest = document_fingerprint(doc)

        approval, created = (
            InstitutionalDocumentAuthorization.objects
            .get_or_create(
                document=doc,
                defaults={
                    'approved_by': actor,
                    'fingerprint': digest,
                },
            )
        )

        if not hmac.compare_digest(
            approval.fingerprint,
            digest,
        ):
            raise ValidationError(
                'Approved receipt changed; review required.'
            )

        return approval

    s = doc.snapshot
    if not isinstance(s,dict) or s.get('schema_version') != 1 or s.get('division') != division or s.get('application_reference') != str(app.reference) or s.get('signatory_role') != 'Director' or s.get('applicant_name') != (str(getattr(owner,'full_name','') or '').strip() or owner.get_username()):
        raise ValidationError('Snapshot mismatch.')
    if doc.kind in ('OFR','ADM'):
        title = app.level.name if division == 'ACADEMY' else app.policy.course.title
        mode = app.learning_mode if division == 'ACADEMY' else None
        free = app.free_enrollment if division == 'ACADEMY' else False
        if s.get('programme') != title or s.get('learning_mode') != mode or s.get('free_enrollment') is not free:
            raise ValidationError('Programme snapshot mismatch.')
    if doc.kind in ('ADM','IDC'):
        if division != 'ACADEMY' or not StudentIdentity.objects.filter(user=owner,number=s.get('student_number')).exists():
            raise ValidationError('Identity mismatch.')
        if doc.kind == 'ADM' and (not app.enrollment_id or s.get('enrollment_id') != app.enrollment_id or s.get('enrolled_at') != app.enrollment.enrolled_at.isoformat()):
            raise ValidationError('Enrollment snapshot mismatch.')
    # Reuse existing eligibility services. Any unexpected new record rolls back.
    service = {'OFR':issue_offer,'ADM':issue_confirmation,'IDC':issue_identity_card}[doc.kind]
    eligible = service(user=owner,division=division,reference=app.reference)
    if eligible.pk != doc.pk:
        raise ValidationError('Eligibility record mismatch.')
    digest = document_fingerprint(doc)
    approval, created = InstitutionalDocumentAuthorization.objects.get_or_create(document=doc,defaults={'approved_by':actor,'fingerprint':digest})
    if not hmac.compare_digest(approval.fingerprint,digest):
        raise ValidationError('Approved record changed; institutional review required.')
    return approval
