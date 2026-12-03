from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from learning.admission_models import AdmissionApplication, AdmissionPolicy, AdmissionStatusHistory, ApplicantProfile
from learning.admission_pricing_models import AcademyAdmissionQuote
from learning.admission_billing_models import AcademyInvoice, AcademyPaymentTransaction
from learning.services.admission_pricing import region_for

@transaction.atomic
def create_invoice(*, user, reference, quote_reference, plan="FULL"):
    if not getattr(settings,'ACADEMY_ADMISSIONS_ENABLED',False):
        raise ValidationError('Admissions are closed.')
    app=AdmissionApplication.objects.select_for_update().filter(applicant=user,reference=reference).first()
    if not app or app.status not in ('QUALIFIED','PAYMENT_REQUIRED') or app.free_enrollment:
        raise ValidationError('Application is not eligible for a paid invoice.')
    if not AdmissionPolicy.objects.filter(level_id=app.level_id,is_open=True).exists():
        raise ValidationError('Admission is closed for this level.')
    q=AcademyAdmissionQuote.objects.filter(application=app,reference=quote_reference).first()
    profile=ApplicantProfile.objects.filter(user=user).first()
    if not q or not profile or q.country!=profile.country or q.region!=region_for(profile.country) or q.currency!=('NGN' if q.region=='NIGERIA' else 'USD') or q.amount<=0 or not q.price_id:
        raise ValidationError('Invalid quotation.')
    from .tuition_clearance import split
    initial, balance = split(q.amount, plan)
    # Country verification is not implemented: never enable live checkout here.
    existing=AcademyInvoice.objects.select_for_update().filter(application=app,status__in=['OPEN','PAID'],installment=1).first()
    # TUITION_PLAN_SWITCH_GUARD_V1
    paid_invoices = AcademyInvoice.objects.select_for_update().filter(
        application=app,
        status='PAID',
    )

    if paid_invoices.exists():
        if (
            existing
            and existing.status == 'PAID'
            and existing.plan == plan
        ):
            return existing

        raise ValidationError(
            'Tuition payment has already been recorded. '
            'Your existing payment plan cannot be replaced. '
            'Please settle only your outstanding balance.'
        )

    if existing:

        # Reuse a valid invoice regardless of pending payment attempts.
        if (
            existing.status == 'OPEN'
            and existing.plan == plan
            and existing.amount == initial
            and existing.currency == q.currency
            and existing.quote.country == q.country
            and existing.expires_at > timezone.now()
        ):
            return existing

        # Only unresolved real or unidentified payments prevent
        # replacement of the underlying financial obligation.
        unresolved = AcademyPaymentTransaction.objects.filter(
            invoice__application=app,
            environment__in=['LIVE', 'LEGACY'],
            status__in=['PENDING', 'REVIEW', 'VERIFIED'],
        ).exists()

        if unresolved:
            raise ValidationError(
                'Your previous invoice has a payment awaiting confirmation. '
                'Please check its payment status before changing your tuition plan.'
            )
    if q.expires_at<=timezone.now() or AcademyInvoice.objects.filter(quote=q).exists():
        raise ValidationError('Request a new quotation.')
    if existing:
        AcademyInvoice.objects.filter(application=app,status='OPEN').update(status='VOID')
    invoice=AcademyInvoice.objects.create(application=app,quote=q,amount=initial,currency=q.currency,expires_at=q.expires_at,plan=plan,installment=1)
    if balance:
        AcademyInvoice.objects.create(application=app,quote=q,amount=balance,currency=q.currency,expires_at=q.expires_at,plan=plan,installment=2)
    if app.status!='PAYMENT_REQUIRED':
        old=app.status; app.status='PAYMENT_REQUIRED'; app.save(update_fields=['status','updated_at'])
        AdmissionStatusHistory.objects.create(application=app,previous_status=old,new_status=app.status,reason='Paid admission invoice created')
    return invoice
