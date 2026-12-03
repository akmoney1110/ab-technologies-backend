from decimal import Decimal, InvalidOperation

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction

from learning.academy_settlement_models import (
    AcademySettlementEvidence,
)


def record_settlement(*, payment, response):

    if not transaction.get_connection().in_atomic_block:
        raise ValidationError(
            "Settlement evidence requires an atomic transaction."
        )

    if (
        getattr(settings, "ACADEMY_PAYMENT_SANDBOX_ENABLED", True)
        or not getattr(
            settings,
            "ACADEMY_LIVE_SETTLEMENT_ENABLED",
            False,
        )
        or getattr(
            settings,
            "ACADEMY_PAID_FIXTURE_TEST_ENABLED",
            False,
        )
    ):
        raise ValidationError(
            "Production settlement evidence is unavailable."
        )

    if (
        payment.environment != "LIVE"
        or payment.status != "VERIFIED"
        or payment.invoice.status != "PAID"
        or not payment.provider_reference
        or not payment.checkout_reference
        or not payment.verified_at
        or payment.amount != payment.invoice.amount
        or payment.currency != payment.invoice.currency
    ):
        raise ValidationError(
            "Invalid settlement state."
        )

    if not isinstance(response, dict):
        raise ValidationError("Invalid provider response.")

    data = response.get("data")

    if not isinstance(data, dict):
        raise ValidationError("Invalid provider evidence.")

    if payment.provider == "PAYSTACK":

        valid = (
            response.get("status") is True
            and data.get("status") == "success"
            and data.get("domain") == "live"
            and data.get("reference") == payment.checkout_reference
            and type(data.get("amount")) is int
            and data["amount"] == int(payment.amount * 100)
        )

    elif payment.provider == "FLUTTERWAVE":

        try:
            valid = (
                response.get("status") == "success"
                and data.get("status") == "successful"
                and data.get("tx_ref") == payment.checkout_reference
                and Decimal(str(data.get("amount"))) == payment.amount
            )

        except (InvalidOperation, ValueError, TypeError):
            valid = False

    else:
        valid = False

    if (
        not valid
        or data.get("currency") != payment.currency
        or str(data.get("id")) != payment.provider_reference
    ):
        raise ValidationError(
            "Provider settlement evidence mismatch."
        )

    snapshot = {
        "schema_version": 1,
        "source": "SERVER_PROVIDER_VERIFICATION",
        "provider": payment.provider,
        "environment": payment.environment,
        "checkout_reference": payment.checkout_reference,
        "provider_reference": payment.provider_reference,
        "amount": str(payment.amount),
        "currency": payment.currency,
        "provider_status": data.get("status"),
        "verified_at": payment.verified_at.isoformat(),
    }

    evidence, created = (
        AcademySettlementEvidence.objects.get_or_create(
            payment=payment,
            defaults={
                "provider": payment.provider,
                "environment": payment.environment,
                "checkout_reference": payment.checkout_reference,
                "provider_reference": payment.provider_reference,
                "amount": payment.amount,
                "currency": payment.currency,
                "evidence": snapshot,
            },
        )
    )

    if (
        evidence.provider != payment.provider
        or evidence.environment != "LIVE"
        or evidence.checkout_reference != payment.checkout_reference
        or evidence.provider_reference != payment.provider_reference
        or evidence.amount != payment.amount
        or evidence.currency != payment.currency
        or evidence.evidence != snapshot
    ):
        raise ValidationError(
            "Existing settlement evidence mismatch."
        )

    return evidence


def require_settlement_evidence(payment):

    evidence = AcademySettlementEvidence.objects.filter(
        payment=payment,
        provider=payment.provider,
        environment="LIVE",
        checkout_reference=payment.checkout_reference,
        provider_reference=payment.provider_reference,
        amount=payment.amount,
        currency=payment.currency,
    ).first()

    if not evidence:
        raise ValidationError(
            "Production settlement evidence is unavailable."
        )

    expected = {
        "schema_version": 1,
        "source": "SERVER_PROVIDER_VERIFICATION",
        "provider": payment.provider,
        "environment": "LIVE",
        "checkout_reference": payment.checkout_reference,
        "provider_reference": payment.provider_reference,
        "amount": str(payment.amount),
        "currency": payment.currency,
        "provider_status": (
            "success"
            if payment.provider == "PAYSTACK"
            else "successful"
        ),
        "verified_at": payment.verified_at.isoformat(),
    }

    if evidence.evidence != expected:
        raise ValidationError(
            "Settlement evidence requires institutional review."
        )

    return evidence
