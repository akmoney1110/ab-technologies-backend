from learning.services.admission_academic_year import application_year, ensure_student_membership
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import transaction
from learning.models import AcademicEnrollment, AcademicFormCycle, AcademicLesson
from learning.admission_models import AdmissionApplication, AdmissionPolicy, ApplicantProfile, AdmissionStatusHistory, StudentIdentity
from learning.admission_catalog import validate_selection
from learning.services.admission_foundation import _issue_identity

def activate_paid(*, user, reference):
    # Internal fixture-only entry point: caller must roll back outer transaction.
    if not (getattr(settings,'ACADEMY_LIVE_SETTLEMENT_ENABLED',False) and not getattr(settings,'ACADEMY_PAYMENT_SANDBOX_ENABLED',True)) and not (settings.DEBUG and getattr(settings,'ACADEMY_PAID_FIXTURE_TEST_ENABLED',False) and transaction.get_connection().in_atomic_block):
        raise ValidationError('Paid activation is unavailable outside an isolated test.')
    return _activate_paid(user=user, reference=reference)

@transaction.atomic
def _activate_paid(*, user, reference):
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
    invoice = app.academy_invoices.select_for_update().filter(status='PAID',installment=1).first()
    if not invoice:
        raise ValidationError('Settled invoice required.')
    from .tuition_clearance import summary, split
    account = summary(app)
    if not account or not account["initial_verified"]:
        raise ValidationError("Verified initial tuition payment required.")
    quote = invoice.quote
    if quote.application_id != app.pk or split(quote.amount, invoice.plan)[0] != invoice.amount or quote.currency != invoice.currency or invoice.amount <= 0 or invoice.currency not in ('NGN','USD'):
        raise ValidationError('Invoice mismatch.')
    payment = invoice.transactions.select_for_update().filter(status='VERIFIED').first()
    if not payment or not payment.provider_reference or not payment.verified_at or payment.amount != invoice.amount or payment.currency != invoice.currency or payment.provider not in ('PAYSTACK','FLUTTERWAVE'):
        raise ValidationError('Verified full payment required.')
    # No production settlement provenance exists yet. Only isolated test execution is supported.
    if not (getattr(settings,'ACADEMY_LIVE_SETTLEMENT_ENABLED',False) and not getattr(settings,'ACADEMY_PAYMENT_SANDBOX_ENABLED',True)) and not (settings.DEBUG and getattr(settings,'ACADEMY_PAID_FIXTURE_TEST_ENABLED',False) and transaction.get_connection().in_atomic_block):
        raise ValidationError('Live settlement is not implemented.')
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
    identity = _issue_identity(user=user, reason='PAYMENT_VERIFIED')
    app.enrollment = enrollment
    app.status = 'ENROLLED'
    app.save(update_fields=['enrollment','status','updated_at'])
    AdmissionStatusHistory.objects.create(application=app, previous_status='PAYMENT_REQUIRED', new_status='ENROLLED', reason='Verified tuition payment')
    return app, identity
