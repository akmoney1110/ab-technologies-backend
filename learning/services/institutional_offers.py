from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from learning.models import (AdmissionApplication, ProfessionalAdmissionApplication, ApplicantProfile, AdmissionPolicy, ProfessionalAdmissionPolicy, EntranceExamAttempt, ProfessionalEntranceAttempt, SchoolProfile, InstitutionalDocument, InstitutionalDocumentSequence)
from learning.admission_catalog import validate_selection

@transaction.atomic
def issue_offer(*, user, division, reference):
    if not getattr(settings, 'ACADEMY_DOCUMENT_OFFERS_ENABLED', False):
        raise ValidationError('Offer issuance disabled.')
    user = get_user_model().objects.select_for_update().get(pk=user.pk)
    if not user.is_active or not ApplicantProfile.objects.filter(user=user).exists():
        raise ValidationError('Active applicant profile required.')
    if division not in ('ACADEMY', 'PROFESSIONAL'):
        raise ValidationError('Invalid division.')
    professional = division == 'PROFESSIONAL'
    flag = 'ACADEMY_PROFESSIONAL_ADMISSIONS_ENABLED' if professional else 'ACADEMY_ADMISSIONS_ENABLED'
    if not getattr(settings, flag, False):
        raise ValidationError('Admissions disabled.')
    model = ProfessionalAdmissionApplication if professional else AdmissionApplication
    app = model.objects.select_for_update().filter(applicant=user, reference=reference).first()
    if not app or app.status not in ('QUALIFIED','PAYMENT_REQUIRED','ENROLLED'):
        raise ValidationError('Qualified application required.')
    if professional:
        policy = ProfessionalAdmissionPolicy.objects.select_for_update().get(pk=app.policy_id)
        if not policy.is_open or policy.course.status != 'PUBLISHED' or not SchoolProfile.objects.filter(pk=2, organization_id=policy.organization_id,is_abtechbridge_school=True).exists():
            raise ValidationError('Course unavailable.')
        if not ProfessionalEntranceAttempt.objects.filter(application=app, exam__policy=policy, status='PASSED', finished_at__isnull=False, score__gte=app.passing_score).exists():
            raise ValidationError('Passed entrance required.')
        title = policy.course.title
        link = {'professional_application':app}
        mode = None
        free = False
    else:
        validate_selection(app.organization, app.level, app.curriculum)
        policy = AdmissionPolicy.objects.select_for_update().get(level=app.level)
        if not policy.is_open:
            raise ValidationError('Admission closed.')
        if app.entrance_required:
            if not EntranceExamAttempt.objects.filter(application=app, exam__policy=policy, passed=True, finished_at__isnull=False, score__gte=app.passing_score).exists():
                raise ValidationError('Passed entrance required.')
        elif app.level_id != 1:
            # Promotion offers are deferred until progression evidence is integrated.
            raise ValidationError('Promotion offer issuance not supported yet.')
        title = app.level.name
        link = {'academy_application':app}
        mode = app.learning_mode
        free = app.free_enrollment
    existing = list(InstitutionalDocument.objects.filter(kind='OFR', **link)[:2])
    if existing:
        if len(existing)!=1 or existing[0].owner_id != user.pk or existing[0].revoked_at:
            raise ValidationError('Existing offer requires institutional review.')
        return existing[0]
    year = timezone.localdate().year
    seq,_ = InstitutionalDocumentSequence.objects.get_or_create(year=year,kind='OFR')
    seq = InstitutionalDocumentSequence.objects.select_for_update().get(pk=seq.pk)
    seq.last_number += 1
    seq.save(update_fields=['last_number'])
    return InstitutionalDocument.objects.create(owner=user, kind='OFR', number=f'FTA-OFR-{year}-{seq.last_number:06d}', snapshot={'schema_version':1,'division':division,'application_reference':str(app.reference),'applicant_name':(str(getattr(user, 'full_name', '') or '').strip() or user.get_username()),'programme':title,'learning_mode':mode,'free_enrollment':free,'signatory_role':'Director','notice':'Admission offer only. Does not confirm enrollment or payment.'}, **link)
