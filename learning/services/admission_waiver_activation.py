from learning.services.admission_academic_year import application_year, ensure_student_membership
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import transaction
from learning.models import AcademicEnrollment, AcademicFormCycle, AcademicLesson
from learning.admission_models import AdmissionApplication, AdmissionPolicy, ApplicantProfile, AdmissionStatusHistory, StudentIdentity
from learning.admission_catalog import validate_selection
from learning.services.admission_foundation import _issue_identity

@transaction.atomic
def activate_waived(*, user, reference):
    user = get_user_model().objects.select_for_update().get(pk=user.pk)
    if not user.is_active:
        raise ValidationError('Inactive account.')
    app = AdmissionApplication.objects.select_for_update().filter(applicant=user, reference=reference).first()
    if app is None:
        raise ValidationError('Application not found.')
    if app.free_enrollment or app.learning_mode not in ('SELF_PACED','LIVE_TEACHER'):
        raise ValidationError('Not eligible for paid enrollment.')
    if app.status == 'ENROLLED':
        enrollment = app.enrollment
        identity = StudentIdentity.objects.filter(user=user).first()
        if not enrollment or not identity or enrollment.student_id != user.pk or enrollment.organization_id != app.organization_id or enrollment.level_id != app.level_id or enrollment.curriculum_id != app.curriculum_id or enrollment.learning_mode != app.learning_mode:
            raise ValidationError('Existing activation requires administrative review.')
        if app.academic_year_id and enrollment.academic_year_id != app.academic_year_id:
            raise ValidationError("Existing enrollment year mismatch.")
        ensure_student_membership(user, app.organization)
        return app, identity
    if not getattr(settings, 'ACADEMY_ADMISSIONS_ENABLED', False) or not getattr(settings, 'ACADEMY_PAID_ACTIVATION_ENABLED', False):
        raise ValidationError('Paid activation is closed.')
    if app.status != 'PAYMENT_REQUIRED' or app.enrollment_id:
        raise ValidationError('Application is not ready for activation.')
    if not ApplicantProfile.objects.filter(user=user).exists():
        raise ValidationError('Complete your applicant profile first.')
    validate_selection(app.organization, app.level, app.curriculum)
    policy = AdmissionPolicy.objects.select_for_update().get(level_id=app.level_id)
    promotion = None
    if app.level_id != 1 and not app.entrance_required:
        from .admission_promotion import eligible_progression
        promotion = eligible_progression(user, app.organization, app.level, app.curriculum)
    if not policy.is_open or (promotion is None and policy.entrance_required != app.entrance_required):
        raise ValidationError('Paid admission is closed.')
    if AcademicEnrollment.objects.filter(student=user, organization=app.organization, level=app.level).exists():
        raise ValidationError('Existing enrollment requires administrative review.')
    if app.entrance_required and not app.entrance_attempts.filter(passed=True, finished_at__isnull=False, score__gte=app.passing_score, exam__policy=policy).exists():
        raise ValidationError('Passed entrance examination required.')
    from academy_finance.models import TuitionWaiver
    if not TuitionWaiver.objects.filter(academic_application=app).exists():
        raise ValidationError('Director waiver required.')
    year = application_year(app)
    ensure_student_membership(user, app.organization)
    enrollment = AcademicEnrollment.objects.create(academic_year=year, student=user, organization=app.organization, level=app.level, curriculum=app.curriculum, learning_mode=app.learning_mode, status='ENROLLED', total_lessons=AcademicLesson.objects.filter(module__subject__term__level=app.level, module__subject__term__curriculum=app.curriculum).count())
    AcademicFormCycle.objects.create(enrollment=enrollment, number=1, status='ACTIVE', is_current=True)
    # FTA_CLASS_FULFILLMENT_V1
    from .enrollment_class_fulfillment import schedule_class_placement
    schedule_class_placement(enrollment=enrollment)
    if promotion is not None:
        from django.utils import timezone
        promotion.to_enrollment = enrollment
        promotion.is_accepted = True
        promotion.accepted_at = timezone.now()
        promotion.full_clean()
        promotion.save(update_fields=['to_enrollment','is_accepted','accepted_at'])
    identity = _issue_identity(user=user, reason='DIRECTOR_WAIVER')
    app.enrollment = enrollment
    app.status = 'ENROLLED'
    app.save(update_fields=['enrollment','status','updated_at'])
    AdmissionStatusHistory.objects.create(application=app, previous_status='PAYMENT_REQUIRED', new_status='ENROLLED', reason='Director tuition waiver')
    return app, identity
