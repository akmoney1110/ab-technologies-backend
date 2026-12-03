"""Internal identity card issuance; only genuine free Form 1 activation supported."""
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from learning.models import (AdmissionApplication, AcademicEnrollment, AcademicFormCycle, StudentIdentity, InstitutionalDocument, InstitutionalDocumentSequence)

@transaction.atomic
def issue_identity_card(*, user, division, reference):
    if not getattr(settings, 'ACADEMY_DOCUMENT_ID_CARDS_ENABLED', False):
        raise ValidationError('Identity card issuance disabled.')
    if division != 'ACADEMY':
        raise ValidationError('Paid and Professional identity cards await production settlement.')
    user = get_user_model().objects.select_for_update().get(pk=user.pk)
    a = AdmissionApplication.objects.select_for_update().filter(applicant=user, reference=reference, status='ENROLLED').first()
    if not user.is_active or not a or not a.enrollment_id:
        raise ValidationError('Activated enrollment required.')
    if a.level_id != 1 or a.learning_mode != 'SELF_PACED' or not a.free_enrollment or a.entrance_required or a.academy_invoices.exists():
        raise ValidationError('Only free Form 1 activation is supported.')
    e = AcademicEnrollment.objects.select_for_update().filter(pk=a.enrollment_id, student=user, organization_id=a.organization_id, level_id=a.level_id, curriculum_id=a.curriculum_id, learning_mode=a.learning_mode, status__in=['ENROLLED','IN_PROGRESS']).first()
    identity = StudentIdentity.objects.filter(user=user).first()
    if not e or not identity or not AcademicFormCycle.objects.filter(enrollment=e,number=1).exists() or not a.history.filter(new_status='ENROLLED',reason='Free Form 1 self-paced activation').exists():
        raise ValidationError('Activation evidence missing.')
    existing = list(InstitutionalDocument.objects.filter(owner=user,kind='IDC')[:2])
    if existing:
        if len(existing)!=1 or existing[0].owner_id!=user.pk or existing[0].revoked_at:
            raise ValidationError('Existing identity card requires review.')
        return existing[0]
    year=timezone.localdate().year
    seq,_=InstitutionalDocumentSequence.objects.get_or_create(year=year,kind='IDC')
    seq=InstitutionalDocumentSequence.objects.select_for_update().get(pk=seq.pk)
    seq.last_number+=1
    seq.save(update_fields=['last_number'])
    return InstitutionalDocument.objects.create(owner=user,academy_application=a,kind='IDC',number=f'FTA-IDC-{year}-{seq.last_number:06d}',snapshot={'schema_version':1,'division':division,'application_reference':str(a.reference),'applicant_name':str(getattr(user,'full_name','') or '').strip() or user.get_username(),'student_number':identity.number,'signatory_role':'Director','notice':'Permanent student identity. Does not establish current enrollment or payment.'})
