from decimal import Decimal, InvalidOperation
from urllib.parse import urlparse
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from learning.professional_payment_models import ProfessionalPaymentTransaction as Payment
from learning.professional_billing_models import ProfessionalInvoice
from .professional_billing import context
from .admission_gateway import config, call

def enabled(provider):
    if provider not in ('PAYSTACK','FLUTTERWAVE') or not getattr(settings,'ACADEMY_PROFESSIONAL_SANDBOX_ENABLED',False):
        raise ValidationError('Professional sandbox checkout disabled or invalid provider.')
    config(provider)

@transaction.atomic
def reserve(user, reference, provider):
    enabled(provider)
    candidate=ProfessionalInvoice.objects.filter(reference=reference,application__applicant=user).first()
    if not candidate: raise ValidationError('Invoice unavailable.')
    a,country,region,currency=context(user,candidate.application.reference)
    i=ProfessionalInvoice.objects.select_for_update().get(pk=candidate.pk,application=a)
    if a.status!='PAYMENT_REQUIRED' or i.status!='OPEN' or i.expires_at<=timezone.now() or i.transactions.exists() or (i.quote.country,i.quote.region,i.currency)!=(country,region,currency) or i.amount!=i.quote.amount or not user.email:
        raise ValidationError('Invoice unavailable or requires reconciliation.')
    return Payment.objects.create(invoice=i,provider=provider,amount=i.amount,currency=i.currency)

def start(user, reference, provider):
    enabled(provider)
    callback=getattr(settings,'ACADEMY_PROFESSIONAL_PAYMENT_RETURN_URL','')
    if urlparse(callback).scheme!='https' or not urlparse(callback).hostname: raise ValidationError('HTTPS return URL required.')
    p=reserve(user,reference,provider); ref=p.reference.hex
    if provider=='PAYSTACK':
        r=call(provider,'POST','/transaction/initialize',dict(email=user.email,amount=int(p.amount*100),currency=p.currency,reference=ref,callback_url=callback)); d=r.get('data') or {}; url=d.get('authorization_url') if r.get('status') is True and d.get('reference')==ref else None
    else:
        r=call(provider,'POST','/payments',dict(tx_ref=ref,amount=str(p.amount),currency=p.currency,redirect_url=callback,customer={'email':user.email})); url=(r.get('data') or {}).get('link') if r.get('status')=='success' else None
    if not isinstance(url,str) or urlparse(url).scheme!='https' or urlparse(url).hostname not in ('checkout.paystack.com','checkout.flutterwave.com'): raise ValidationError('Checkout unavailable; reconcile existing transaction.')
    return p,url

def verify(user, reference):
    p=Payment.objects.filter(reference=reference,invoice__application__applicant=user).first()
    if not p: raise ValidationError('Transaction unavailable.')
    enabled(p.provider); ref=p.reference.hex
    if p.provider=='PAYSTACK':
        r=call(p.provider,'GET','/transaction/verify/'+ref); d=r.get('data') or {}; success=r.get('status') is True and d.get('status')=='success' and d.get('domain')=='test'; match=d.get('reference')==ref and type(d.get('amount')) is int and d['amount']==int(p.amount*100)
    else:
        r=call(p.provider,'GET','/transactions/verify_by_reference?tx_ref='+ref); d=r.get('data') or {}; success=r.get('status')=='success' and d.get('status')=='successful'
        try: match=d.get('tx_ref')==ref and Decimal(str(d.get('amount')))==p.amount
        except (InvalidOperation,ValueError): match=False
    if not success: return p
    with transaction.atomic():
        i=ProfessionalInvoice.objects.select_for_update().get(pk=p.invoice_id); p=Payment.objects.select_for_update().get(pk=p.pk)
        if p.status not in ('PENDING','REVIEW'): raise ValidationError('Transaction requires manual review.')
        p.status='REVIEW'; p.save(update_fields=['status'])
        match=match and d.get('currency')==p.currency and bool(d.get('id')) and i.amount==p.amount and i.currency==p.currency
    if not match: raise ValidationError('Provider details mismatch; manual review required.')
    return p
