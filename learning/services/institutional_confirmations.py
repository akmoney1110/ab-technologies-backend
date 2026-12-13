"""Internal confirmation issuance; only genuine free Form 1 activation supported."""
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from learning.models import (AdmissionApplication, AcademicEnrollment, AcademicFormCycle, StudentIdentity, InstitutionalDocument, InstitutionalDocumentSequence)

@transaction.atomic
def issue_confirmation(*, user, division, reference):
    if not getattr(settings, 'ACADEMY_DOCUMENT_CONFIRMATIONS_ENABLED', False):
        raise ValidationError('Confirmation issuance disabled.')
    if division != 'ACADEMY':
        raise ValidationError('Paid and Professional confirmations await production settlement.')
    user = get_user_model().objects.select_for_update().get(pk=user.pk)
    a = AdmissionApplication.objects.select_for_update().filter(applicant=user, reference=reference, status='ENROLLED').first()
    if not user.is_active or not a or not a.enrollment_id:
        raise ValidationError('Activated enrollment required.')
    if a.free_enrollment:
        if a.level_id != 1 or a.learning_mode != 'SELF_PACED' or a.entrance_required or a.academy_invoices.exists():
            raise ValidationError('Invalid free admission.')
        reason = 'Free Form 1 self-paced activation'
    elif a.history.filter(new_status='ENROLLED', reason='Director tuition waiver').exists():
        # FTA_WAIVER_CONFIRMATION_V1
        from academy_finance.models import TuitionWaiver
        waiver = TuitionWaiver.objects.filter(academic_application=a, professional_application__isnull=True, amount__gt=0, currency__in=['NGN','USD']).first()
        if not waiver or not waiver.reason.strip() or not a.history.filter(new_status='PAYMENT_REQUIRED', reason='Director waiver authorization').exists() and not a.history.filter(previous_status='PAYMENT_REQUIRED', new_status='ENROLLED', reason='Director tuition waiver').exists():
            raise ValidationError('Official waiver evidence missing.')
        if a.academy_invoices.exclude(status='VOID').exists():
            raise ValidationError('Waiver invoice requires review.')
        reason = 'Director tuition waiver'
    else:
        from .tuition_clearance import summary
        from .academy_settlement_evidence import require_settlement_evidence
        account = summary(a)
        if not account or not account['initial_verified']:
            raise ValidationError('Initial tuition not verified.')
        invoice = a.academy_invoices.get(installment=1, status='PAID')
        payments = list(invoice.transactions.filter(environment='LIVE', status='VERIFIED', amount=invoice.amount, currency=invoice.currency, verified_at__isnull=False).exclude(provider_reference='').exclude(provider_reference__isnull=True)[:2])
        if len(payments) != 1:
            raise ValidationError('Settlement requires review.')
        require_settlement_evidence(payments[0])
        reason = 'Verified tuition payment' 
    e = AcademicEnrollment.objects.select_for_update().filter(pk=a.enrollment_id, student=user, organization_id=a.organization_id, level_id=a.level_id, curriculum_id=a.curriculum_id, learning_mode=a.learning_mode, status__in=['ENROLLED','IN_PROGRESS','COMPLETED']).first()
    identity = StudentIdentity.objects.filter(user=user).first()
    if not e or not identity or not AcademicFormCycle.objects.filter(enrollment=e,number=1).exists() or not a.history.filter(new_status='ENROLLED',reason=reason).exists():
        raise ValidationError('Activation evidence missing.')
    existing = list(InstitutionalDocument.objects.filter(academy_application=a,kind='ADM')[:2])
    if existing:
        if len(existing)!=1 or existing[0].owner_id!=user.pk or existing[0].revoked_at:
            raise ValidationError('Existing confirmation requires review.')
        return existing[0]
    year=timezone.localdate().year
    seq,_=InstitutionalDocumentSequence.objects.get_or_create(year=year,kind='ADM')
    seq=InstitutionalDocumentSequence.objects.select_for_update().get(pk=seq.pk)
    seq.last_number+=1
    seq.save(update_fields=['last_number'])
    return InstitutionalDocument.objects.create(owner=user,academy_application=a,kind='ADM',number=f'FTA-ADM-{year}-{seq.last_number:06d}',snapshot={'schema_version':1,'division':division,'application_reference':str(a.reference),'applicant_name':str(getattr(user,'full_name','') or '').strip() or user.get_username(),'programme':a.level.name,'learning_mode':a.learning_mode,'student_number':identity.number,'enrollment_id':e.pk,'enrolled_at':e.enrolled_at.isoformat(),'free_enrollment':a.free_enrollment,'signatory_role':'Director','notice':'Confirmed free Form 1 self-paced enrollment.' if a.free_enrollment else ('Confirmed enrollment under Director-authorized tuition waiver.' if reason == 'Director tuition waiver' else 'Confirmed paid enrollment.')})
