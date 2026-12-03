"""Server-owned routing. Missing configuration denies checkout."""
from django.conf import settings
from django.core.exceptions import ValidationError
from .admission_pricing import region_for
from learning.admission_models import ApplicantProfile

PROVIDERS = ('PAYSTACK', 'FLUTTERWAVE')

def resolve(country, currency, rules):
    region = region_for(country)
    if currency not in ('NGN', 'USD'):
        raise ValidationError('Unsupported tuition currency.')
    if currency != ('NGN' if region == 'NIGERIA' else 'USD'):
        raise ValidationError('Residence and invoice currency differ. Contact admissions.')
    for scope in (country, region):
        key = f'{scope}:{currency}'
        if key in rules:
            selected = rules[key]
            if not isinstance(selected, (list, tuple)) or any(p not in PROVIDERS for p in selected):
                raise ValidationError('Invalid payment routing configuration.')
            return list(dict.fromkeys(selected))
    return []

def providers_for(invoice):
    profile = ApplicantProfile.objects.filter(user_id=invoice.application.applicant_id).first()
    if not profile or not all(str(getattr(profile, f, '') or '').strip() for f in ('country','address_line','city','state_province')):
        raise ValidationError('Complete your residential address.')
    if profile.country != invoice.quote.country:
        raise ValidationError('Residence changed since quotation. Contact admissions for reconciliation.')
    return resolve(profile.country, invoice.currency, getattr(settings, 'ACADEMY_PAYMENT_ROUTES', {}))
