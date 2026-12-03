from datetime import timedelta
from django.conf import settings
from django.core.exceptions import ValidationError
from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone
from learning.models import ApplicantProfile, SchoolProfile
from learning.professional_admission_models import ProfessionalAdmissionApplication as Application, ProfessionalAdmissionHistory as History
from learning.professional_exam_models import ProfessionalEntranceAttempt
from learning.professional_billing_models import ProfessionalPrice, ProfessionalQuote, ProfessionalInvoice
from .admission_pricing import region_for

def context(user, reference):
    if not getattr(settings,'ACADEMY_PROFESSIONAL_ADMISSIONS_ENABLED',False) or not getattr(settings,'ACADEMY_PROFESSIONAL_BILLING_ENABLED',False):
        raise ValidationError('Professional billing is closed.')
    user=get_user_model().objects.select_for_update().get(pk=user.pk)
    a=Application.objects.select_for_update().filter(applicant=user,reference=reference).first()
    if not user.is_active or not a or a.status not in ('QUALIFIED','PAYMENT_REQUIRED'):
        raise ValidationError('Application not eligible for billing.')
    p=a.policy
    if not p.is_open or p.course.status!='PUBLISHED' or not SchoolProfile.objects.filter(pk=2,is_abtechbridge_school=True,organization_id=p.organization_id).exists():
        raise ValidationError('Course unavailable.')
    if not ProfessionalEntranceAttempt.objects.filter(application=a,status='PASSED',score__gte=a.passing_score).exists():
        raise ValidationError('Passed entrance examination required.')
    profile=ApplicantProfile.objects.select_for_update().filter(user=user).first()
    if not profile: raise ValidationError('Applicant profile required.')
    region=region_for(profile.country)
    return a,profile.country,region,'NGN' if region=='NIGERIA' else 'USD'

@transaction.atomic
def create_quote(*,user,reference):
    a,country,region,currency=context(user,reference)
    price=ProfessionalPrice.objects.select_for_update().filter(policy=a.policy,region=region,currency=currency,is_active=True).first()
    if not price: raise ValidationError('Price unavailable.')
    now=timezone.now()
    fields=dict(application=a,price=price,country=country,region=region,currency=currency,amount=price.amount)
    return ProfessionalQuote.objects.filter(**fields,expires_at__gt=now).exclude(professionalinvoice__status='VOID').order_by('-pk').first() or ProfessionalQuote.objects.create(**fields,expires_at=now+timedelta(minutes=30))

@transaction.atomic
def create_invoice(*,user,reference,quote_reference):
    a,country,region,currency=context(user,reference)
    q=ProfessionalQuote.objects.select_for_update().filter(application=a,reference=quote_reference).first()
    now=timezone.now()
    if not q or (q.country,q.region,q.currency)!=(country,region,currency): raise ValidationError('Invalid quote.')
    old=ProfessionalInvoice.objects.select_for_update().filter(application=a,status__in=['OPEN','PAID']).first()
    if old and old.status=='PAID': raise ValidationError('Invoice already paid.')
    if q.expires_at<=now: raise ValidationError('Quote expired.')
    if old and old.quote_id==q.pk: return old
    if old: raise ValidationError('Existing open invoice; contact support.')
    if ProfessionalInvoice.objects.filter(quote=q).exists(): raise ValidationError('Quote already used.')
    invoice=ProfessionalInvoice.objects.create(application=a,quote=q,amount=q.amount,currency=q.currency,expires_at=q.expires_at)
    if a.status!='PAYMENT_REQUIRED':
        previous=a.status; a.status='PAYMENT_REQUIRED'; a.save(update_fields=['status','updated_at'])
        History.objects.create(application=a,previous_status=previous,new_status=a.status,reason='Professional invoice created')
    return invoice
