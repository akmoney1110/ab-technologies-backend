from learning.services.admission_academic_year import get_current_academic_year
from django.db import transaction
from django.core.exceptions import ValidationError
from django.contrib.auth import get_user_model
from django.utils import timezone
from learning.admission_models import (StudentIdentity, StudentIdentitySequence, ApplicantProfile, AdmissionApplication, AdmissionPolicy, AdmissionStatusHistory)

@transaction.atomic
def create_application(*, user, organization, level, curriculum, learning_mode):
    # Internal service only. Caller must establish authorized academy organization.
    user = get_user_model().objects.select_for_update().get(pk=user.pk)
    if not user.is_active or not ApplicantProfile.objects.filter(user=user).exists():
        raise ValidationError('Complete your applicant profile first.')
    if curriculum.programme_id != level.programme_id or not curriculum.is_active or not level.is_active or not level.programme.is_active:
        raise ValidationError('Invalid or inactive academic selection.')
    from learning.admission_catalog import validate_selection
    validate_selection(organization, level, curriculum)
    if learning_mode not in ('SELF_PACED','LIVE_TEACHER'):
        raise ValidationError('Invalid learning mode.')
    policy = AdmissionPolicy.objects.select_for_update().get(level=level)
    if not policy.is_open:
        raise ValidationError('Admission is closed.')
    status = AdmissionApplication.Status.EXAM_REQUIRED if policy.entrance_required else AdmissionApplication.Status.QUALIFIED
    existing = AdmissionApplication.objects.filter(applicant=user, organization=organization, level=level).exclude(status__in=['ENROLLED','CANCELLED']).first()
    if existing:
        if existing.curriculum_id != curriculum.pk or existing.learning_mode != learning_mode:
            raise ValidationError('An active application already exists for this level.')
        return existing
    from .admission_eligibility import enforce_new_application
    enforce_new_application(user, organization, level)
    app = AdmissionApplication.objects.create(applicant=user, organization=organization, academic_year=get_current_academic_year(organization), level=level, curriculum=curriculum, learning_mode=learning_mode, status=status, entrance_required=policy.entrance_required, free_enrollment=policy.free_self_paced and learning_mode=='SELF_PACED', passing_score=policy.passing_score)
    AdmissionStatusHistory.objects.create(application=app,new_status=status,reason='Application created')
    return app

@transaction.atomic
def _issue_identity(*, user, reason):
    """Private primitive. Future verified exam/payment/activation services only."""
    if reason not in ('ENTRANCE_PASSED','PAYMENT_VERIFIED','FREE_ENROLLMENT','DIRECTOR_WAIVER'):
        raise ValidationError('Invalid issuance reason.')
    user = get_user_model().objects.select_for_update().get(pk=user.pk)
    existing = StudentIdentity.objects.filter(user=user).first()
    if existing:
        return existing
    year = timezone.localdate().year
    sequence, _ = StudentIdentitySequence.objects.get_or_create(year=year)
    sequence = StudentIdentitySequence.objects.select_for_update().get(pk=sequence.pk)
    sequence.last_number += 1
    sequence.save(update_fields=['last_number'])
    return StudentIdentity.objects.create(user=user, number=f'FTA-{year}-{sequence.last_number:06d}', reason=reason)
