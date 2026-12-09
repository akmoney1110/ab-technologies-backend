"""Internal fixture-only activation. Never expose as a public endpoint."""
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from learning.models import Enrollment, StudentIdentity, SchoolProfile
from learning.professional_admission_models import ProfessionalAdmissionApplication as Application, ProfessionalAdmissionHistory as History
from learning.professional_billing_models import ProfessionalInvoice
from learning.professional_payment_models import ProfessionalPaymentTransaction
from learning.professional_exam_models import ProfessionalEntranceAttempt

@transaction.atomic
def activate_fixture(*, user, reference):
    if not all(getattr(settings, key, False) is True for key in ('ACADEMY_PROFESSIONAL_ADMISSIONS_ENABLED','ACADEMY_PROFESSIONAL_ACTIVATION_ENABLED','ACADEMY_PROFESSIONAL_FIXTURE_TEST_ENABLED')):
        raise ValidationError('Fixture activation disabled.')
    if not getattr(settings, 'DEBUG', False):
        raise ValidationError('Fixture activation requires DEBUG.')
    user = get_user_model().objects.select_for_update().get(pk=user.pk)
    a = Application.objects.select_for_update().filter(applicant=user, reference=reference).first()
    if not user.is_active or not a or a.status not in ('PAYMENT_REQUIRED','ENROLLED'):
        raise ValidationError('Application not eligible.')
    p = a.policy
    if p.course.status != 'PUBLISHED' or not SchoolProfile.objects.filter(pk=2,organization_id=p.organization_id,is_abtechbridge_school=True).exists():
        raise ValidationError('Invalid course or institution.')
    if not ProfessionalEntranceAttempt.objects.filter(application=a,exam__policy=p,status='PASSED',score__gte=a.passing_score,finished_at__isnull=False).exists():
        raise ValidationError('Passed entrance required.')
    i = ProfessionalInvoice.objects.select_for_update().filter(application=a,status='PAID').first()
    if not i or i.amount <= 0 or i.currency not in ('NGN','USD') or i.quote.application_id != a.pk or i.quote.price.policy_id != p.pk or (i.amount,i.currency)!=(i.quote.amount,i.quote.currency):
        raise ValidationError('Valid paid invoice required.')
    t = ProfessionalPaymentTransaction.objects.select_for_update().filter(invoice=i,status='VERIFIED').first()
    if not t or (t.amount,t.currency)!=(i.amount,i.currency) or not t.verified_at or t.verified_at>timezone.now() or t.provider not in ('PAYSTACK','FLUTTERWAVE') or not (t.provider_reference or '').startswith('fixture-'):
        raise ValidationError('Verified synthetic payment required.')
    if not StudentIdentity.objects.filter(user=user).exists():
        raise ValidationError('Permanent identity required.')
    if a.status=='ENROLLED':
        e=Enrollment.objects.select_for_update().filter(pk=a.enrollment_id,user=user,course=p.course,status__in=['ENROLLED','IN_PROGRESS','COMPLETED']).first()
        if not e: raise ValidationError('Invalid existing enrollment.')
        return e
    if Enrollment.objects.filter(user=user,course=p.course).exists():
        raise ValidationError('Existing enrollment requires review.')
    e=Enrollment.objects.create(user=user,course=p.course,status='ENROLLED')
    a.enrollment=e; a.status='ENROLLED'; a.save(update_fields=['enrollment','status','updated_at'])
    History.objects.create(application=a,previous_status='PAYMENT_REQUIRED',new_status='ENROLLED',reason='Synthetic fixture activation only')
    return e


# FTA_OFFICIAL_PROFESSIONAL_ACTIVATION_V1

@transaction.atomic
def activate_official(*, user, reference):

    from .professional_live_gateway import verify_settlement

    if not all(
        getattr(settings, key, False) is True
        for key in (
            "ACADEMY_PROFESSIONAL_ADMISSIONS_ENABLED",
            "ACADEMY_PROFESSIONAL_ACTIVATION_ENABLED",
            "ACADEMY_PROFESSIONAL_LIVE_SETTLEMENT_ENABLED",
        )
    ):
        raise ValidationError("Official activation disabled.")

    if getattr(
        settings,
        "ACADEMY_PROFESSIONAL_FIXTURE_TEST_ENABLED",
        False,
    ):
        raise ValidationError("Fixture mode must be disabled.")

    user = get_user_model().objects.select_for_update().get(
        pk=user.pk
    )

    a = Application.objects.select_for_update().filter(
        applicant=user,
        reference=reference,
    ).first()

    if (
        not user.is_active
        or not a
        or a.status not in ("PAYMENT_REQUIRED", "ENROLLED")
    ):
        raise ValidationError("Application not eligible.")

    p = a.policy

    if (
        p.course.status != "PUBLISHED"
        or not SchoolProfile.objects.filter(
            pk=2,
            organization_id=p.organization_id,
            is_abtechbridge_school=True,
        ).exists()
    ):
        raise ValidationError("Invalid institution or programme.")

    if not ProfessionalEntranceAttempt.objects.filter(
        application=a,
        exam__policy=p,
        status="PASSED",
        score__gte=a.passing_score,
        finished_at__isnull=False,
    ).exists():
        raise ValidationError("Passed entrance required.")

    invoice = ProfessionalInvoice.objects.select_for_update().filter(
        application=a,
        status="PAID",
    ).first()

    if (
        not invoice
        or invoice.quote.application_id != a.pk
        or invoice.quote.price.policy_id != p.pk
        or invoice.amount != invoice.quote.amount
        or invoice.currency != invoice.quote.currency
    ):
        raise ValidationError("Invalid paid invoice.")

    payment = ProfessionalPaymentTransaction.objects.select_for_update().filter(
        invoice=invoice,
        environment="LIVE",
        status="VERIFIED",
    ).first()

    if not payment:
        raise ValidationError("Official payment required.")

    verify_settlement(payment)

    if not StudentIdentity.objects.filter(user=user).exists():
        raise ValidationError("Permanent student identity required.")

    if a.status == "ENROLLED":

        enrollment = Enrollment.objects.filter(
            pk=a.enrollment_id,
            user=user,
            course=p.course,
            status__in=["ENROLLED", "IN_PROGRESS", "COMPLETED"],
        ).first()

        if not enrollment:
            raise ValidationError("Invalid existing enrollment.")

        return enrollment

    if Enrollment.objects.filter(
        user=user,
        course=p.course,
    ).exists():
        raise ValidationError(
            "Existing enrollment requires administrator review."
        )

    enrollment = Enrollment.objects.create(
        user=user,
        course=p.course,
        status="ENROLLED",
    )

    a.enrollment = enrollment
    a.status = "ENROLLED"

    a.save(update_fields=[
        "enrollment",
        "status",
        "updated_at",
    ])

    History.objects.create(
        application=a,
        previous_status="PAYMENT_REQUIRED",
        new_status="ENROLLED",
        reason="Verified official professional payment",
    )

    return enrollment
