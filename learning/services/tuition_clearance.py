from decimal import Decimal, ROUND_HALF_UP
from django.core.exceptions import ValidationError
from learning.admission_billing_models import AcademyInvoice

def split(amount, plan):
    if plan == 'FULL': return amount, Decimal('0.00')
    if plan != 'FLEXIBLE': raise ValidationError('Invalid tuition plan.')
    first=(amount*Decimal('0.70')).quantize(Decimal('0.01'),rounding=ROUND_HALF_UP)
    if first<=0 or first>=amount: raise ValidationError('Tuition too small for installments.')
    return first, amount-first

def verified(invoice):
    from django.conf import settings
    from django.db import transaction
    environments = ['LIVE']
    if settings.DEBUG and getattr(settings,'ACADEMY_PAID_FIXTURE_TEST_ENABLED',False) and transaction.get_connection().in_atomic_block:
        environments.append('LEGACY')
    return invoice.status=='PAID' and invoice.transactions.filter(status='VERIFIED',environment__in=environments,amount=invoice.amount,currency=invoice.currency,verified_at__isnull=False).exclude(provider_reference__isnull=True).exclude(provider_reference='').exists()

def summary(app):
    from academy_finance.models import TuitionWaiver
    waiver = TuitionWaiver.objects.filter(academic_application=app).first()
    if waiver:
        return dict(plan='FULL',currency=waiver.currency,total=str(waiver.amount),paid='0.00',waived=str(waiver.amount),balance='0.00',cleared=True,initial_verified=False,financial_basis='DIRECTOR_WAIVER')
    rows=list(app.academy_invoices.filter(status__in=['OPEN','PAID']).select_related('quote').order_by('installment'))
    if not rows: return None
    first=rows[0]; total=first.quote.amount
    paid=sum((i.amount for i in rows if verified(i)),Decimal('0.00'))
    expected=split(total,first.plan)
    valid=(len(rows)==(2 if first.plan=='FLEXIBLE' else 1) and all(i.installment==n+1 and i.quote_id==first.quote_id and i.currency==first.quote.currency and i.plan==first.plan and i.amount==expected[n] for n,i in enumerate(rows)))
    return dict(plan=first.plan,currency=first.currency,total=str(total),paid=str(paid),balance=str(max(total-paid,Decimal('0.00'))),cleared=valid and paid==total,initial_verified=valid and verified(first))

def require_financial_clearance(enrollment):
    from learning.admission_models import AdmissionApplication
    apps=AdmissionApplication.objects.filter(enrollment=enrollment,free_enrollment=False)
    for app in apps:
        account=summary(app)
        if not account or not account['cleared']:
            raise ValidationError('Financial clearance required. Settle your outstanding Form tuition before starting the Overall Form Examination.')
