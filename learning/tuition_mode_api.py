from django.conf import settings
from django.db import transaction
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from learning.admission_api import Base
from learning.admission_models import AdmissionApplication, AdmissionPolicy, AdmissionStatusHistory, ApplicantProfile
from learning.admission_pricing_models import AcademyFormPrice
from learning.admission_billing_models import AcademyInvoice, AcademyPaymentTransaction
from learning.services.admission_pricing import region_for, create_quote
from learning.services.admission_billing import create_invoice
from learning.services.tuition_clearance import split
from learning.admission_billing_api import payload

class Selection(serializers.Serializer):
    learning_mode = serializers.ChoiceField(choices=['SELF_PACED','LIVE_TEACHER'])
    plan = serializers.ChoiceField(choices=['FULL','FLEXIBLE'], default='FULL')
    confirm = serializers.BooleanField(default=False)
    amount = serializers.DecimalField(max_digits=12, decimal_places=2, required=False)
    currency = serializers.ChoiceField(choices=['NGN','USD'], required=False)

@transaction.atomic
def configure(user, reference, data):
    app = AdmissionApplication.objects.select_for_update().filter(applicant=user, reference=reference).first()
    if not user.is_active or not app or app.status not in ('QUALIFIED','PAYMENT_REQUIRED') or app.enrollment_id or app.free_enrollment:
        raise DjangoValidationError('This application cannot change its tuition configuration.')
    policy = AdmissionPolicy.objects.select_for_update().get(level_id=app.level_id)
    if not policy.is_open:
        raise DjangoValidationError('Admission is closed.')
    mode = data['learning_mode']
    if policy.free_self_paced and mode == 'SELF_PACED':
        raise DjangoValidationError('Free self-paced admission must use the free enrollment workflow.')
    rows = AcademyInvoice.objects.select_for_update().filter(application=app)
    if rows.filter(status='PAID').exists() or AcademyPaymentTransaction.objects.filter(invoice__application=app, environment__in=['LIVE','LEGACY'], status__in=['PENDING','REVIEW','VERIFIED']).exists():
        raise DjangoValidationError('Resolve existing payments before changing tuition.')
    profile = ApplicantProfile.objects.select_for_update().filter(user=user).first()
    if not profile:
        raise DjangoValidationError('Complete your applicant profile.')
    region = region_for(profile.country)
    currency = 'NGN' if region == 'NIGERIA' else 'USD'
    price = AcademyFormPrice.objects.select_for_update().filter(level_id=app.level_id, region=region, currency=currency, learning_mode=mode, is_active=True).first()
    if not price:
        raise DjangoValidationError('This learning mode has no active tuition price.')
    first, balance = split(price.amount, data['plan'])
    result = dict(learning_mode=mode, amount=str(price.amount), currency=currency, initial=str(first), balance=str(balance))
    if not data['confirm']:
        return result
    if data.get('amount') != price.amount or data.get('currency') != currency:
        raise DjangoValidationError('Tuition price changed. Request a new quotation.')
    old = app.learning_mode
    if old != mode:
        rows.filter(status='OPEN').update(status='VOID')
        app.learning_mode = mode
        app.save(update_fields=['learning_mode','updated_at'])
        AdmissionStatusHistory.objects.create(application=app, previous_status=app.status, new_status=app.status, reason=f'Learning mode changed: {old} to {mode}')
    quote = create_quote(user=user, reference=reference)
    invoice = create_invoice(user=user, reference=reference, quote_reference=quote.reference, plan=data['plan'])
    return {**result, 'invoice': payload(invoice)}

class TuitionMode(Base):
    def post(self, request, reference):
        self.require_enabled()
        s = Selection(data=request.data)
        s.is_valid(raise_exception=True)
        try:
            return Response(configure(request.user, reference, s.validated_data))
        except DjangoValidationError as e:
            raise ValidationError(e.messages)
