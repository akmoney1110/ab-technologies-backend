
import os
import logging
logger = logging.getLogger(__name__)
from decimal import Decimal
from urllib.parse import urlparse
import requests
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from learning.admission_billing_models import AcademyInvoice, AcademyPaymentTransaction as Payment
from learning.admission_models import AdmissionApplication, AdmissionPolicy


def config(provider, environment=None):
    if provider not in ('PAYSTACK','FLUTTERWAVE'):
        raise ValidationError('Unknown provider.')
    sandbox = getattr(settings, 'ACADEMY_PAYMENT_SANDBOX_ENABLED', True)
    environment = environment or ('TEST' if sandbox else 'LIVE')
    if environment not in ('TEST','LIVE'):
        raise ValidationError('Legacy payment requires manual reconciliation.')
    sandbox = environment == 'TEST'
    key = os.environ.get(provider + '_' + environment + '_SECRET_KEY', '') or os.environ.get(provider + '_SECRET_KEY', '')
    prefix = ('sk_test_' if sandbox else 'sk_live_') if provider == 'PAYSTACK' else ('FLWSECK_TEST-' if sandbox else 'FLWSECK-')
    if not key.startswith(prefix) or (not sandbox and ('TEST' in key[:20] or not getattr(settings,'ACADEMY_LIVE_SETTLEMENT_ENABLED',False) or getattr(settings,'ACADEMY_PAYMENT_SANDBOX_ENABLED',True))):
        raise ValidationError('Payment credentials or settlement mode unavailable.')
    return key


def call(provider, method, path, payload=None, environment=None):
    base = {'PAYSTACK':'https://api.paystack.co','FLUTTERWAVE':'https://api.flutterwave.com/v3'}[provider]
    try:
        response = requests.request(method, base + path, json=payload, headers={'Authorization':'Bearer '+config(provider, environment)}, timeout=(5,20), allow_redirects=False)
        response.raise_for_status()
        data = response.json()
        if not isinstance(data, dict): raise ValueError()
        return data
    except (requests.RequestException, ValueError):
        raise ValidationError(
            'Payment confirmation is temporarily unavailable. '
            'Please check your payment status again shortly.'
        )


def start(user, reference, provider):
    # Academy checkout is strictly LIVE.
    environment = 'LIVE'

    if (
        getattr(settings, 'ACADEMY_PAYMENT_SANDBOX_ENABLED', True)
        or not getattr(settings, 'ACADEMY_LIVE_SETTLEMENT_ENABLED', False)
    ):
        raise ValidationError(
            'Live Academy payments are not enabled.'
        )

    live_key = config(provider, environment='LIVE')
    # Recheck previous attempts before deciding whether checkout is available.
    candidate = AcademyInvoice.objects.filter(reference=reference, application__applicant=user).first()
    if candidate:
        # Provider reconciliation must not block another provider.
        for previous in candidate.transactions.filter(
            provider=provider,
            environment='LIVE',
            status='PENDING',
        ):
            try:
                verify(user, previous.reference)
            except ValidationError:
                logger.warning(
                    'Provider verification deferred: %s',
                    previous.reference,
                )
    callback = getattr(settings,'ACADEMY_PAYMENT_RETURN_URL','')
    parsed = urlparse(callback)
    sandbox = getattr(settings, 'ACADEMY_PAYMENT_SANDBOX_ENABLED', True)

    local_test = (
        settings.DEBUG
        and parsed.scheme == 'http'
        and parsed.hostname in ('localhost', '127.0.0.1')
        and parsed.port == 5173
        and parsed.path == '/academy/payment/callback'
        and not parsed.username
        and not parsed.password
    )

    secure_url = (
        parsed.scheme == 'https'
        and bool(parsed.hostname)
        and parsed.hostname not in (
            'your-actual-host',
            'your-domain.com',
        )
    )

    if not (local_test or secure_url):
        raise ValidationError(
            'Configure a valid Academy payment return URL.'
        )
    with transaction.atomic():
        app = AdmissionApplication.objects.select_for_update().filter(academy_invoices__reference=reference,applicant=user).first()
        if not app or app.status not in ('PAYMENT_REQUIRED','ENROLLED') or app.free_enrollment or not getattr(settings,'ACADEMY_ADMISSIONS_ENABLED',False) or not AdmissionPolicy.objects.filter(level_id=app.level_id,is_open=True).exists():
            raise ValidationError('Application is not eligible.')
        invoice=AcademyInvoice.objects.select_for_update().get(reference=reference,application=app)
        from .payment_routing import providers_for
        if provider not in providers_for(invoice):
            raise ValidationError('Provider not available for your residence.')
        existing = invoice.transactions.filter(environment=environment,status='PENDING',provider=provider).first()
        if existing and existing.checkout_url and invoice.status == 'OPEN' and (invoice.installment == 2 and app.status == 'ENROLLED' or invoice.installment == 1 and app.status == 'PAYMENT_REQUIRED' and invoice.expires_at > timezone.now()):
            return existing, existing.checkout_url
        if invoice.status!='OPEN'  or (invoice.installment==1 and (app.status!='PAYMENT_REQUIRED' or invoice.expires_at<=timezone.now())) or (invoice.installment==2 and app.status!='ENROLLED') or invoice.transactions.filter(status='VERIFIED').exists():
            raise ValidationError('Invoice unavailable or existing transaction requires reconciliation.')
        if environment == 'LIVE':
            unresolved = Payment.objects.filter(
                invoice__application=app,
                environment='LIVE',
                status__in=['PENDING', 'REVIEW'],
            ).first()

            if unresolved:
                raise ValidationError(
                    'You have an unresolved payment session. '
                    'Resume or verify that payment before '
                    'starting another transaction.'
                )

        if existing:
            raise ValidationError(
                'This provider has an unresolved payment session. '
                'Please verify its status before retrying.'
            )

        if invoice.transactions.filter(
            environment='LEGACY',
            status__in=['PENDING', 'REVIEW'],
        ).exists():
            raise ValidationError(
                'An older payment requires administrator review.'
            )

        if not user.email:
            raise ValidationError('Email required.')
        p=Payment.objects.create(invoice=invoice,provider=provider,amount=invoice.amount,currency=invoice.currency,environment=environment)
        p.checkout_reference = environment.lower() + '-' + p.reference.hex
        p.save(update_fields=['checkout_reference'])
    from urllib.parse import urlencode, urlsplit, urlunsplit, parse_qsl

    parts = urlsplit(callback)
    query = dict(parse_qsl(parts.query))
    query['academy_reference'] = str(p.reference)
    callback = urlunsplit((
        parts.scheme,
        parts.netloc,
        parts.path,
        urlencode(query),
        ''
    ))

    ref=p.checkout_reference
    if provider == 'PAYSTACK':
        endpoint = 'https://api.paystack.co/transaction/initialize'
        payload = {'email':user.email,'amount':int(p.amount*100),'currency':p.currency,'reference':ref,'callback_url':callback}
    else:
        endpoint = 'https://api.flutterwave.com/v3/payments'

        customer = {
        'email': user.email,
        'name': (user.full_name or '').strip() or user.email,
    }

        phone = getattr(user, 'phone_number', None)

        if phone:
            customer['phone_number'] = str(phone).strip()

        payload = {
        'amount': str(p.amount),
        'tx_ref': ref,
        'currency': p.currency,
        'redirect_url': callback,

        'payment_options': (
            'card, banktransfer, ussd, account'
            if p.currency == 'NGN'
            else 'card'
        ),

        'customer': customer,

        'customizations': {
            'title': 'First Tech Academy',
            'description': 'Academy Tuition Payment',
        },

        'configuration': {
            'session_duration': 30,
            'max_retry_attempt': 5,
        },

        'meta': {
            'student_name': customer['name'],
            'invoice_reference': str(p.invoice.reference),
            'academy_payment_reference': str(p.reference),
        },
    }
    try:
        response = requests.post(endpoint, json=payload, headers={'Authorization':'Bearer '+live_key,'Accept':'application/json'},timeout=(5,20),allow_redirects=False)
        result = response.json()
    except (requests.RequestException, ValueError):
        logger.warning('Checkout response uncertain: %s %s',provider,ref)
        raise ValidationError('We are checking your payment session. Please refresh payment status before trying again.')
    if not isinstance(result, dict):
        raise ValidationError('We are checking your payment session. Please refresh payment status.')
    d = result.get('data')
    d = d if isinstance(d,dict) else {}
    url = d.get('authorization_url' if provider=='PAYSTACK' else 'link')
    accepted = response.ok and (result.get('status') is True and d.get('reference')==ref if provider=='PAYSTACK' else result.get('status')=='success')
    # No redirect was sent to the customer. Only definite authentication or
    # validation rejection is released; duplicates and ambiguous responses remain protected.
    message = str(result.get('message') or '').lower()
    rejected = result.get('status') is False if provider=='PAYSTACK' else result.get('status')=='error'
    definitive = response.status_code in (401,403) or (response.status_code in (400,422) and any(word in message for word in ('invalid currency','currency not supported','invalid redirect','invalid callback','invalid email','invalid amount','required field')) and not any(word in message for word in ('duplicate','already','reference')))
    if rejected and definitive and not url:
        Payment.objects.filter(pk=p.pk,status='PENDING',checkout_url='').update(status='FAILED')
        logger.warning('Checkout rejected: provider=%s ref=%s http=%s',provider,ref,response.status_code)
        raise ValidationError('This payment provider could not open checkout. Please choose another available provider.')
    try:
        parsed_url = urlparse(url) if isinstance(url,str) else None
        valid = parsed_url and parsed_url.scheme=='https' and not parsed_url.username and not parsed_url.password and parsed_url.port in (None,443) and parsed_url.hostname in (
            {'checkout.paystack.com'}
            if provider == 'PAYSTACK'
            else (
                {
                    'checkout.flutterwave.com',
                    'checkout-v2.dev-flutterwave.com',
                }
                if environment == 'TEST'
                else {'checkout.flutterwave.com'}
            )
        )
    except ValueError:
        valid = False
    if not accepted or not valid:
        logger.warning('Checkout response not accepted: provider=%s ref=%s http=%s accepted=%s valid_url=%s',provider,ref,response.status_code,accepted,bool(valid))
        raise ValidationError('We could not open this payment session. We are checking its status before allowing another payment.')
    p.checkout_url = url
    p.save(update_fields=["checkout_url"])
    return p,url


def activate_verified_payment(user, payment):
    """
    Academic activation is separate from financial settlement.

    An activation failure must not invalidate a confirmed
    payment or require the student to pay again.
    """

    if (
        payment.environment != 'LIVE'
        or payment.status != 'VERIFIED'
        or not payment.provider_reference
        or not payment.verified_at
    ):
        return False

    invoice = payment.invoice

    if invoice.status != 'PAID':
        return False

    if invoice.installment != 1:
        return True

    try:
        from .admission_paid_activation import activate_paid

        activate_paid(
            user=user,
            reference=invoice.application.reference,
        )

        return True

    except Exception:
        logger.exception(
            'Verified payment retained; academic activation '
            'requires recovery. Payment=%s Application=%s',
            payment.reference,
            invoice.application.reference,
        )

        return False



def lookup_payment_confirmation(payment, endpoint):
    """
    Retrieve authoritative provider confirmation.

    A missing transaction is not proof of failure or success.
    Preserve the existing checkout until settlement is confirmed.
    """
    import requests

    provider = payment.provider

    if provider == "PAYSTACK":
        base = "https://api.paystack.co"
    elif provider == "FLUTTERWAVE":
        base = "https://api.flutterwave.com/v3"
    else:
        raise ValidationError("Unsupported payment provider.")

    key = config(provider, environment=payment.environment)

    try:
        response = requests.get(
            base + endpoint,
            headers={
                "Authorization": "Bearer " + key,
                "Accept": "application/json",
            },
            timeout=(5, 20),
            allow_redirects=False,
        )

        result = response.json()

    except (requests.RequestException, ValueError):
        raise ValidationError(
            "Payment confirmation is temporarily unavailable. "
            "Please check your payment status again shortly."
        )

    if not isinstance(result, dict):
        raise ValidationError("Invalid provider response.")

    message = str(result.get("message") or "").strip().lower()

    missing_transaction = (
        response.status_code in (400, 404)
        and (
            (
                provider == "PAYSTACK"
                and result.get("status") is False
                and message.rstrip(".") ==
                    "transaction reference not found"
            )
            or (
                provider == "FLUTTERWAVE"
                and result.get("status") == "error"
                and message.rstrip(".") ==
                    "no transaction was found for this id"
            )
        )
    )

    if missing_transaction:
        logger.info(
            "Awaiting provider transaction: %s %s",
            provider,
            payment.reference,
        )
        return None

    if not response.ok:
        logger.warning(
            "Provider verification unavailable: %s HTTP %s",
            provider,
            response.status_code,
        )

        raise ValidationError(
            "Payment confirmation is temporarily unavailable. "
            "Please check your payment status again shortly."
        )

    return result


def verify(user, reference):
    p=Payment.objects.filter(reference=reference,invoice__application__applicant=user).first()
    if not p: raise ValidationError('Transaction not found.')
    if p.status == 'FAILED' and p.environment == 'LEGACY': return p
    if p.environment == 'LEGACY':
        from .payment_recovery import identify_legacy
        p = identify_legacy(p)
    config(p.provider, p.environment)
    if p.status == 'VERIFIED':
        activate_verified_payment(user, p)

        from .receipt_recovery import recover_payment_receipt

        transaction.on_commit(
            lambda payment_id=p.pk:
                recover_payment_receipt(payment_id)
        )

        p.refresh_from_db()
        return p
    sandbox = p.environment == 'TEST'
    ref = p.checkout_reference
    if not ref: raise ValidationError('Missing provider reference.')
    if p.provider=='PAYSTACK':
        r = lookup_payment_confirmation(
            p,
            '/transaction/verify/' + ref,
        )

        if r is None:
            p.refresh_from_db()
            return p

        d = r.get('data') or {}
        if not isinstance(d, dict):
            raise ValidationError(
                'Unexpected provider response; reconciliation required.'
            )
        success=r.get('status') is True and d.get('status')=='success' and d.get('domain')==('test' if sandbox else 'live')
        match=d.get('reference')==ref and type(d.get('amount')) is int and d['amount']==int(p.amount*100)
    else:
        r = lookup_payment_confirmation(
            p,
            '/transactions/verify_by_reference?tx_ref=' + ref,
        )

        if r is None:
            p.refresh_from_db()
            return p

        d = r.get('data') or {}
        if not isinstance(d, dict):
            raise ValidationError(
                'Unexpected provider response; reconciliation required.'
            )
        success=r.get('status')=='success' and d.get('status')=='successful'
        try: match=d.get('tx_ref')==ref and Decimal(str(d.get('amount')))==p.amount
        except Exception: match=False
    if not success:
        # Only release a confirmed terminal failure, or an abandoned TEST checkout.
        # Live abandoned checkouts may still accept payment and must be resumed.
        status = d.get('status')
        # A failed attempt does not necessarily close
        # the hosted payment session.
        #
        # Live sessions remain protected until their
        # terminal state is independently established.

        terminal = (
            (
                sandbox
                and p.provider == 'PAYSTACK'
                and r.get('status') is True
                and status == 'failed'
            )
            or (
                sandbox
                and p.provider == 'PAYSTACK'
                and r.get('status') is True
                and status == 'abandoned'
            )
            or (
                sandbox
                and p.provider == 'FLUTTERWAVE'
                and r.get('status') == 'success'
                and status == 'failed'
            )
        )
        domain_ok = p.provider != 'PAYSTACK' or d.get('domain') == ('test' if sandbox else 'live')
        if terminal and match and domain_ok and d.get('currency') == p.currency:
            Payment.objects.filter(pk=p.pk,status='PENDING').update(status='FAILED')
            p.refresh_from_db()
        return p
    external=d.get('id')
    with transaction.atomic():
        from django.contrib.auth import get_user_model
        get_user_model().objects.select_for_update().get(pk=user.pk)
        app=AdmissionApplication.objects.select_for_update().get(pk=p.invoice.application_id)
        invoice=AcademyInvoice.objects.select_for_update().get(pk=p.invoice_id)
        p=Payment.objects.select_for_update().get(pk=p.pk)
        if p.status=='VERIFIED': return p
        if not match or d.get('currency')!=p.currency or not external or invoice.amount!=p.amount or invoice.currency!=p.currency:
            raise ValidationError('Provider details mismatch; manual review required.')
        if sandbox:
            p.status='REVIEW'
            p.provider_reference=str(external)
            p.verified_at=timezone.now()
            p.save(update_fields=['status','provider_reference','verified_at'])
            return p
        if invoice.status != 'OPEN':
            # Preserve evidence of an additional successful payment
            # without settling the same invoice twice.
            p.provider_reference = str(external)
            p.verified_at = timezone.now()
            p.status = 'REVIEW'
            p.save(update_fields=[
                'provider_reference',
                'verified_at',
                'status',
            ])
            logger.error(
                'Additional successful payment requires review: %s',
                p.reference,
            )
            return p
        p.provider_reference=str(external)
        p.verified_at=timezone.now()
        p.status='VERIFIED'
        p.save(update_fields=['provider_reference','verified_at','status'])
        invoice.status='PAID'
        invoice.save(update_fields=['status'])

        from .academy_settlement_evidence import record_settlement

        record_settlement(payment=p, response=r)

        # FTA_CAPTURE_PAYMENT_TERM_APPOINTMENTS_V1

        from academy_finance.commission_config import (
            COMMISSION_EFFECTIVE_AT,
        )

        from academy_finance.services.term_payment_snapshots import (
            capture_term_payment_snapshot,
        )

        if (
            p.environment == "LIVE"
            and p.verified_at
            and p.verified_at >= COMMISSION_EFFECTIVE_AT
        ):
            capture_term_payment_snapshot(payment=p)



        # FTA_FINANCIAL_CAPTURE_HOOK_V1
        try:
            from academy_finance.services.settlement_hooks import (
                schedule_financial_capture,
            )

            schedule_financial_capture(
                payment=p,
                response=r,
            )

        except Exception:
            logger.exception(
                "Unable to schedule academic financial capture: %s",
                p.pk,
            )

        from .receipt_recovery import recover_payment_receipt

        transaction.on_commit(
            lambda payment_id=p.pk:
                recover_payment_receipt(payment_id)
        )


        # Payment and invoice settlement must commit
        # before academic activation is attempted.

        if invoice.installment == 1:
            payment_id = p.pk

            def activate_after_commit():
                try:
                    confirmed = Payment.objects.get(
                        pk=payment_id
                    )

                    activate_verified_payment(
                        user,
                        confirmed,
                    )

                except Exception:
                    logger.exception(
                        'Post-settlement activation deferred: %s',
                        payment_id,
                    )

            transaction.on_commit(activate_after_commit)

    p.refresh_from_db()
    return p
