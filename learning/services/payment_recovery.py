import requests
from django.core.exceptions import ValidationError
from django.db import transaction
from learning.admission_billing_models import AcademyPaymentTransaction as Payment


def identify_legacy(p):
    # Historical Paystack references are deterministic. Never infer mode from current settings.
    from .admission_gateway import config
    if p.provider != 'PAYSTACK':
        raise ValidationError('Historical payment requires administrator review.')
    for mode in ('TEST', 'LIVE'):
        try:
            key = config(p.provider, mode)
        except ValidationError:
            continue
        for sep in ('-', '_'):
            ref = mode.lower() + sep + p.reference.hex
            try:
                r = requests.get('https://api.paystack.co/transaction/verify/'+ref, headers={'Authorization':'Bearer '+key}, timeout=(5,15), allow_redirects=False)
                data = r.json()
            except (requests.RequestException, ValueError):
                continue
            d = data.get('data') or {}
            if not (r.status_code == 200 and data.get('status') is True and isinstance(d,dict) and d.get('reference') == ref and d.get('domain') == mode.lower() and d.get('currency') == p.currency and d.get('amount') == int(p.amount*100)):
                continue
            with transaction.atomic():
                current = Payment.objects.select_for_update().get(pk=p.pk)
                if current.environment == 'LEGACY':
                    current.environment = mode
                    current.checkout_reference = ref
                    current.save(update_fields=['environment','checkout_reference'])
                return current
    raise ValidationError('Historical payment could not be confirmed; administrator review required.')


def reconcile_invoice(invoice):
    from django.db.models import Q
    from .admission_gateway import verify

    candidates = invoice.transactions.filter(
        Q(status='PENDING')
        |
        Q(
            status='VERIFIED',
            environment='LIVE',
            invoice__installment=1,
            invoice__application__status='PAYMENT_REQUIRED',
        )
    ).select_related(
        'invoice__application__applicant'
    )

    for p in candidates:
        try:
            verify(
                p.invoice.application.applicant,
                p.reference,
            )
        except ValidationError:
            continue
