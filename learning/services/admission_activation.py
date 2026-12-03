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
def activate_free(*, user, reference):
    user = get_user_model().objects.select_for_update().get(pk=user.pk)
    if not user.is_active:
        raise ValidationError('Inactive account.')
    app = AdmissionApplication.objects.select_for_update().filter(applicant=user, reference=reference).first()
    if app is None:
        raise ValidationError('Application not found.')
    if app.level_id != 1 or app.learning_mode != 'SELF_PACED' or not app.free_enrollment or app.entrance_required:
        raise ValidationError('Not eligible for free enrollment.')
    if app.status == 'ENROLLED':
        enrollment = app.enrollment
        identity = StudentIdentity.objects.filter(user=user).first()
        if not enrollment or not identity or enrollment.student_id != user.pk or enrollment.organization_id != app.organization_id or enrollment.level_id != app.level_id or enrollment.curriculum_id != app.curriculum_id or enrollment.learning_mode != app.learning_mode:
            raise ValidationError('Existing activation requires administrative review.')
        if app.academic_year_id and enrollment.academic_year_id != app.academic_year_id:
            raise ValidationError("Existing enrollment year mismatch.")
        ensure_student_membership(user, app.organization)
        return app, identity
    if not getattr(settings, 'ACADEMY_ADMISSIONS_ENABLED', False) or not getattr(settings, 'ACADEMY_FREE_ACTIVATION_ENABLED', False):
        raise ValidationError('Free activation is closed.')
    if app.status != 'QUALIFIED' or app.enrollment_id:
        raise ValidationError('Application is not ready for activation.')
    if not ApplicantProfile.objects.filter(user=user).exists():
        raise ValidationError('Complete your applicant profile first.')
    validate_selection(app.organization, app.level, app.curriculum)
    policy = AdmissionPolicy.objects.select_for_update().get(level_id=app.level_id)
    if not policy.is_open or not policy.free_self_paced or policy.entrance_required:
        raise ValidationError('Free admission is closed.')
    if AcademicEnrollment.objects.filter(student=user, organization=app.organization, level=app.level).exists():
        raise ValidationError('Existing enrollment requires administrative review.')
    if app.academy_invoices.exists():
        raise ValidationError('Application has billing records; review required.')
    year = application_year(app)
    ensure_student_membership(user, app.organization)
    enrollment = AcademicEnrollment.objects.create(academic_year=year, student=user, organization=app.organization, level=app.level, curriculum=app.curriculum, learning_mode='SELF_PACED', status='ENROLLED', total_lessons=AcademicLesson.objects.filter(module__subject__term__level=app.level, module__subject__term__curriculum=app.curriculum).count())
    AcademicFormCycle.objects.create(enrollment=enrollment, number=1, status='ACTIVE', is_current=True)
    identity = _issue_identity(user=user, reason='FREE_ENROLLMENT')
    app.enrollment = enrollment
    app.status = 'ENROLLED'
    app.save(update_fields=['enrollment','status','updated_at'])
    AdmissionStatusHistory.objects.create(application=app, previous_status='QUALIFIED', new_status='ENROLLED', reason='Free Form 1 self-paced activation')
    return app, identity
