from django.apps import apps
from django.utils import timezone

from academy_finance.services.ledger import (
    FinanceError,
    money,
)


def require(condition, message):

    if not condition:
        raise FinanceError(message)


def validate_payment_identity(*, payment):

    require(
        payment.pk is not None,
        "Saved payment required.",
    )

    require(
        payment.environment == "LIVE",
        "Live payment required.",
    )

    require(
        payment.status == "VERIFIED",
        "Payment has not been verified.",
    )

    require(
        payment.invoice.status == "PAID",
        "Invoice has not been paid.",
    )

    require(
        payment.provider in (
            "PAYSTACK",
            "FLUTTERWAVE",
        ),
        "Unsupported payment provider.",
    )

    require(
        payment.currency in ("NGN", "USD"),
        "Unsupported currency.",
    )

    require(
        money(payment.amount) > 0,
        "Invalid payment amount.",
    )

    require(
        payment.amount == payment.invoice.amount,
        "Payment amount does not match invoice.",
    )

    require(
        payment.currency == payment.invoice.currency,
        "Payment currency does not match invoice.",
    )

    require(
        bool(payment.provider_reference),
        "Provider reference is missing.",
    )

    require(
        bool(payment.checkout_reference),
        "Checkout reference is missing.",
    )

    require(
        payment.verified_at is not None
        and payment.verified_at <= timezone.now(),
        "Invalid verification timestamp.",
    )

    duplicate_invoice = type(payment).objects.filter(
        invoice_id=payment.invoice_id,
        status="VERIFIED",
    ).exclude(
        pk=payment.pk
    ).exists()

    require(
        not duplicate_invoice,
        "Multiple verified payments for one invoice.",
    )

    return True


def validate_academic_evidence(*, payment):

    Payment = apps.get_model(
        "learning",
        "AcademyPaymentTransaction",
    )

    Evidence = apps.get_model(
        "learning",
        "AcademySettlementEvidence",
    )

    require(
        isinstance(payment, Payment)
        and payment.pk is not None,
        "Academic payment required.",
    )

    payment = Payment.objects.get(
        pk=payment.pk
    )

    validate_payment_identity(
        payment=payment
    )

    try:

        evidence = Evidence.objects.get(
            payment=payment
        )

    except Evidence.DoesNotExist:

        raise FinanceError(
            "Academic settlement evidence missing."
        )

    require(
        evidence.environment == payment.environment,
        "Evidence environment mismatch.",
    )

    require(
        evidence.provider == payment.provider,
        "Evidence provider mismatch.",
    )

    require(
        evidence.checkout_reference
        == payment.checkout_reference,
        "Evidence checkout reference mismatch.",
    )

    require(
        evidence.provider_reference
        == payment.provider_reference,
        "Evidence provider reference mismatch.",
    )

    require(
        evidence.amount == payment.amount,
        "Evidence amount mismatch.",
    )

    require(
        evidence.currency == payment.currency,
        "Evidence currency mismatch.",
    )

    payload = evidence.evidence

    require(
        isinstance(payload, dict),
        "Invalid evidence payload.",
    )

    expected = {
        "environment": payment.environment,
        "provider": payment.provider,
        "checkout_reference": payment.checkout_reference,
        "provider_reference": payment.provider_reference,
        "currency": payment.currency,
    }

    for key, value in expected.items():

        require(
            payload.get(key) == value,
            f"Settlement payload mismatch: {key}.",
        )

    require(
        money(payload.get("amount"))
        == payment.amount,
        "Settlement payload amount mismatch.",
    )

    require(
        evidence.confirmed_at is not None
        and evidence.confirmed_at <= timezone.now(),
        "Invalid evidence confirmation timestamp.",
    )

    return {
        "division": "ACADEMIC",
        "payment_id": payment.pk,
        "invoice_id": payment.invoice_id,
        "evidence_id": evidence.pk,
        "provider": payment.provider,
        "currency": payment.currency,
        "gross_amount": str(payment.amount),
        "identity_validated": True,
        "processing_fee": None,
        "funds_availability_verified": False,
        "allocation_authorized": False,
    }


def validate_professional_evidence(*, payment):

    Payment = apps.get_model(
        "learning",
        "ProfessionalPaymentTransaction",
    )

    require(
        isinstance(payment, Payment)
        and payment.pk is not None,
        "Professional payment required.",
    )

    payment = Payment.objects.get(
        pk=payment.pk
    )

    validate_payment_identity(
        payment=payment
    )

    from learning.services.professional_live_gateway import (
        verify_settlement,
    )

    verify_settlement(payment)

    return {
        "division": "PROFESSIONAL",
        "payment_id": payment.pk,
        "invoice_id": payment.invoice_id,
        "provider": payment.provider,
        "currency": payment.currency,
        "gross_amount": str(payment.amount),
        "identity_validated": True,
        "processing_fee": None,
        "funds_availability_verified": False,
        "allocation_authorized": False,
    }


def validate_settlement_identity(*, payment):

    label = payment._meta.label_lower

    if label == "learning.academypaymenttransaction":

        return validate_academic_evidence(
            payment=payment
        )

    if label == "learning.professionalpaymenttransaction":

        return validate_professional_evidence(
            payment=payment
        )

    raise FinanceError(
        "Unsupported payment model."
    )
