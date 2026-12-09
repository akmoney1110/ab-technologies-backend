"""First Tech Academy — Official professional payment settlement."""

import json
import hmac

from decimal import Decimal, InvalidOperation
from urllib.parse import (
    urlparse,
    urlsplit,
    urlunsplit,
    urlencode,
    parse_qsl,
)

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from django.utils.crypto import salted_hmac

from learning.professional_payment_models import (
    ProfessionalPaymentTransaction as Payment,
)

from learning.professional_billing_models import (
    ProfessionalInvoice,
)

from learning.professional_admission_models import (
    ProfessionalAdmissionApplication as Application,
)

from .professional_billing import context
from .admission_gateway import config, call
from .payment_routing import providers_for


def require(condition, message):

    if not condition:
        raise ValidationError(message)


def require_live(provider):

    require(
        getattr(
            settings,
            "ACADEMY_PROFESSIONAL_LIVE_SETTLEMENT_ENABLED",
            False,
        ) is True,
        "Official professional payments are disabled.",
    )

    require(
        not getattr(
            settings,
            "ACADEMY_PROFESSIONAL_FIXTURE_TEST_ENABLED",
            False,
        ),
        "Fixture mode must be disabled.",
    )

    config(provider, environment="LIVE")


def digest(evidence):

    payload = json.dumps(
        evidence,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )

    return salted_hmac(
        "fta.professional.payment.settlement.v1",
        payload,
        secret=getattr(
            settings,
            "PROFESSIONAL_SETTLEMENT_SIGNING_KEY",
            settings.SECRET_KEY,
        ),
        algorithm="sha256",
    ).hexdigest()


def settlement_snapshot(payment):

    invoice = payment.invoice

    return {
        "schema": 1,
        "source": "SERVER_PROVIDER_VERIFICATION",
        "environment": payment.environment,
        "payment_reference": str(payment.reference),
        "checkout_reference": payment.checkout_reference,
        "provider": payment.provider,
        "provider_reference": payment.provider_reference,
        "invoice_id": invoice.pk,
        "invoice_reference": str(invoice.reference),
        "application_id": invoice.application_id,
        "student_id": invoice.application.applicant_id,
        "course_id": invoice.application.policy.course_id,
        "amount": format(payment.amount, ".2f"),
        "currency": payment.currency,
        "verified_at": payment.verified_at.isoformat(),
    }


def verify_settlement(payment):

    require(
        payment.environment == "LIVE"
        and payment.status == "VERIFIED"
        and payment.invoice.status == "PAID"
        and payment.provider_reference
        and payment.checkout_reference
        and payment.verified_at
        and payment.verified_at <= timezone.now()
        and payment.amount == payment.invoice.amount
        and payment.currency == payment.invoice.currency,
        "Invalid official settlement.",
    )

    require(
        not payment.provider_reference.startswith("fixture-"),
        "Synthetic payment cannot authorize enrollment.",
    )

    require(
        payment.settlement_evidence
        == settlement_snapshot(payment),
        "Settlement evidence mismatch.",
    )

    require(
        hmac.compare_digest(
            payment.settlement_digest,
            digest(payment.settlement_evidence),
        ),
        "Settlement integrity verification failed.",
    )

    return True


@transaction.atomic
def reserve(user, reference, provider):

    require_live(provider)

    candidate = ProfessionalInvoice.objects.filter(
        reference=reference,
        application__applicant=user,
    ).first()

    require(candidate is not None, "Invoice unavailable.")

    a, country, region, currency = context(
        user,
        candidate.application.reference,
    )

    invoice = ProfessionalInvoice.objects.select_for_update().get(
        pk=candidate.pk,
        application=a,
    )

    require(
        a.status == "PAYMENT_REQUIRED"
        and invoice.status == "OPEN"
        and invoice.expires_at > timezone.now()
        and invoice.amount == invoice.quote.amount
        and invoice.currency == invoice.quote.currency
        and invoice.quote.application_id == a.pk
        and invoice.quote.price.policy_id == a.policy_id
        and (
            invoice.quote.country,
            invoice.quote.region,
            invoice.currency,
        ) == (country, region, currency)
        and bool(user.email),
        "Invoice unavailable.",
    )

    require(
        provider in providers_for(invoice),
        "Payment provider unavailable for your residence.",
    )

    existing = Payment.objects.filter(
        invoice__application=a,
        status__in=["PENDING", "REVIEW", "VERIFIED"],
    ).first()

    if existing:

        if (
            existing.invoice_id == invoice.pk
            and existing.environment == "LIVE"
            and existing.provider == provider
            and existing.status == "PENDING"
            and existing.checkout_url
        ):
            return existing, False

        raise ValidationError(
            "An existing payment requires reconciliation."
        )

    payment = Payment.objects.create(
        invoice=invoice,
        provider=provider,
        amount=invoice.amount,
        currency=invoice.currency,
        environment="LIVE",
    )

    payment.checkout_reference = (
        "pro-live-" + payment.reference.hex
    )

    payment.save(update_fields=["checkout_reference"])

    return payment, True


def start(user, reference, provider):

    require_live(provider)

    callback = getattr(
        settings,
        "ACADEMY_PROFESSIONAL_PAYMENT_RETURN_URL",
        "",
    )

    parsed = urlparse(callback)

    require(
        parsed.scheme == "https"
        and bool(parsed.hostname)
        and not parsed.username
        and not parsed.password,
        "A secure professional payment return URL is required.",
    )

    payment, created = reserve(
        user,
        reference,
        provider,
    )

    if not created:
        return payment, payment.checkout_url

    parts = urlsplit(callback)
    query = dict(parse_qsl(parts.query))

    query["professional_reference"] = str(payment.reference)

    callback = urlunsplit((
        parts.scheme,
        parts.netloc,
        parts.path,
        urlencode(query),
        "",
    ))

    ref = payment.checkout_reference

    if provider == "PAYSTACK":

        response = call(
            provider,
            "POST",
            "/transaction/initialize",
            {
                "email": user.email,
                "amount": int(payment.amount * 100),
                "currency": payment.currency,
                "reference": ref,
                "callback_url": callback,
            },
            environment="LIVE",
        )

        data = response.get("data") or {}

        url = (
            data.get("authorization_url")
            if response.get("status") is True
            and data.get("reference") == ref
            else None
        )

    else:

        response = call(
            provider,
            "POST",
            "/payments",
            {
                "tx_ref": ref,
                "amount": str(payment.amount),
                "currency": payment.currency,
                "redirect_url": callback,
                "customer": {
                    "email": user.email,
                },
            },
            environment="LIVE",
        )

        url = (
            (response.get("data") or {}).get("link")
            if response.get("status") == "success"
            else None
        )

    require(
        isinstance(url, str)
        and urlparse(url).scheme == "https"
        and urlparse(url).hostname in (
            "checkout.paystack.com",
            "checkout.flutterwave.com",
        ),
        "Checkout unavailable. Reconcile the existing payment.",
    )

    Payment.objects.filter(
        pk=payment.pk,
        status="PENDING",
    ).update(checkout_url=url)

    payment.refresh_from_db()

    return payment, url


def verify(user, reference):

    payment = Payment.objects.filter(
        reference=reference,
        invoice__application__applicant=user,
        environment="LIVE",
    ).first()

    require(payment is not None, "Transaction unavailable.")

    require_live(payment.provider)

    if payment.status == "VERIFIED":
        verify_settlement(payment)
        return payment

    require(
        payment.status in ("PENDING", "REVIEW"),
        "Transaction requires reconciliation.",
    )

    ref = payment.checkout_reference

    require(
        ref == "pro-live-" + payment.reference.hex,
        "Invalid checkout reference.",
    )

    if payment.provider == "PAYSTACK":

        response = call(
            payment.provider,
            "GET",
            "/transaction/verify/" + ref,
            environment="LIVE",
        )

        data = response.get("data") or {}

        success = (
            response.get("status") is True
            and data.get("status") == "success"
        )

        matched = (
            data.get("domain") == "live"
            and data.get("reference") == ref
            and type(data.get("amount")) is int
            and data["amount"] == int(payment.amount * 100)
        )

    else:

        response = call(
            payment.provider,
            "GET",
            "/transactions/verify_by_reference?tx_ref=" + ref,
            environment="LIVE",
        )

        data = response.get("data") or {}

        success = (
            response.get("status") == "success"
            and data.get("status") == "successful"
        )

        try:

            matched = (
                data.get("tx_ref") == ref
                and Decimal(str(data.get("amount")))
                == payment.amount
            )

        except (InvalidOperation, ValueError, TypeError):
            matched = False

    if not success:
        return payment

    external_id = str(data.get("id") or "").strip()

    matched = (
        matched
        and data.get("currency") == payment.currency
        and bool(external_id)
        and len(external_id) <= 128
        and not external_id.startswith("fixture-")
    )

    if not matched:

        Payment.objects.filter(
            pk=payment.pk,
            status__in=["PENDING", "REVIEW"],
        ).update(status="REVIEW")

        raise ValidationError(
            "Provider details mismatch. Manual review required."
        )

    with transaction.atomic():

        application = Application.objects.select_for_update().get(
            pk=payment.invoice.application_id,
            applicant=user,
        )

        invoice = ProfessionalInvoice.objects.select_for_update().get(
            pk=payment.invoice_id,
            application=application,
        )

        payment = Payment.objects.select_for_update().get(
            pk=payment.pk,
            invoice=invoice,
            environment="LIVE",
        )

        if payment.status == "VERIFIED":
            verify_settlement(payment)
            return payment

        require(
            payment.status in ("PENDING", "REVIEW")
            and invoice.status == "OPEN"
            and application.status == "PAYMENT_REQUIRED"
            and payment.amount == invoice.amount
            and payment.currency == invoice.currency
            and invoice.quote.application_id == application.pk
            and invoice.quote.price.policy_id == application.policy_id
            and invoice.amount == invoice.quote.amount
            and invoice.currency == invoice.quote.currency,
            "Payment settlement requires manual review.",
        )

        require(
            not Payment.objects.filter(
                provider=payment.provider,
                provider_reference=external_id,
            ).exclude(pk=payment.pk).exists(),
            "Provider transaction already recorded.",
        )

        invoice.status = "PAID"
        invoice.save(update_fields=["status"])

        payment.invoice = invoice
        payment.provider_reference = external_id
        payment.verified_at = timezone.now()
        payment.status = "VERIFIED"

        payment.settlement_evidence = settlement_snapshot(
            payment
        )

        payment.settlement_digest = digest(
            payment.settlement_evidence
        )

        payment.save(update_fields=[
            "provider_reference",
            "verified_at",
            "status",
            "settlement_evidence",
            "settlement_digest",
        ])

        verify_settlement(payment)

        from academy_finance.services.professional_live_snapshot import capture
        capture(payment)

        # FTA_FINANCIAL_CAPTURE_HOOK_V1
        try:
            from academy_finance.services.settlement_hooks import (
                schedule_financial_capture,
            )

            schedule_financial_capture(
                payment=payment,
                response=response,
            )

        except Exception:
            import logging

            logging.getLogger(__name__).exception(
                "Unable to schedule professional financial capture: %s",
                payment.pk,
            )

        return payment
