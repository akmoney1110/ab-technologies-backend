import json

from django.apps import apps
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils.crypto import (
    salted_hmac,
    constant_time_compare,
)

from academy_finance.models import (
    PaymentFinancialEvidence,
)

from academy_finance.services.ledger import (
    FinanceError,
    money,
)

from academy_finance.services.settlement import (
    validate_settlement_identity,
)

from academy_finance.services.provider_fees import (
    extract_provider_fees,
)


def require(condition, message):

    if not condition:
        raise FinanceError(message)


def sign_evidence(snapshot):

    serialized = json.dumps(
        snapshot,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    )

    return salted_hmac(
        "fta.financial.evidence.v1",
        serialized,
        secret=getattr(
            settings,
            "ACADEMY_FINANCIAL_EVIDENCE_SIGNING_KEY",
            settings.SECRET_KEY,
        ),
        algorithm="sha256",
    ).hexdigest()


def verify_evidence_signature(record):

    require(
        constant_time_compare(
            record.evidence_digest,
            sign_evidence(record.evidence),
        ),
        "Financial evidence signature mismatch.",
    )

    return True


def payment_model_context(payment):

    label = payment._meta.label_lower

    if label == "learning.academypaymenttransaction":

        return (
            "ACADEMIC",
            "academic_payment",
            apps.get_model(
                "learning",
                "AcademyPaymentTransaction",
            ),
        )

    if label == "learning.professionalpaymenttransaction":

        return (
            "PROFESSIONAL",
            "professional_payment",
            apps.get_model(
                "learning",
                "ProfessionalPaymentTransaction",
            ),
        )

    raise FinanceError("Unsupported payment model.")


def validate_provider_response(*, payment, response):

    require(
        isinstance(response, dict),
        "Invalid provider response.",
    )

    data = response.get("data")

    require(
        isinstance(data, dict),
        "Invalid provider data.",
    )

    require(
        str(data.get("id") or "")
        == payment.provider_reference,
        "Provider transaction mismatch.",
    )

    require(
        data.get("currency") == payment.currency,
        "Provider currency mismatch.",
    )

    if payment.provider == "PAYSTACK":

        require(
            response.get("status") is True
            and data.get("status") == "success"
            and data.get("domain") == "live"
            and data.get("reference")
            == payment.checkout_reference
            and type(data.get("amount")) is int
            and data["amount"]
            == int(payment.amount * 100),
            "Paystack payment evidence mismatch.",
        )

    elif payment.provider == "FLUTTERWAVE":

        require(
            response.get("status") == "success"
            and data.get("status") == "successful"
            and data.get("tx_ref")
            == payment.checkout_reference
            and money(data.get("amount"))
            == payment.amount,
            "Flutterwave payment evidence mismatch.",
        )

    else:

        raise FinanceError(
            "Unsupported payment provider."
        )


def build_financial_snapshot(*, payment, response):

    division, field, model = payment_model_context(
        payment
    )

    payment = model.objects.get(pk=payment.pk)

    validate_settlement_identity(
        payment=payment
    )

    try:

        if division == "ACADEMIC":

            from learning.services.academy_settlement_evidence import (
                require_settlement_evidence,
            )

            require_settlement_evidence(payment)

        else:

            from learning.services.professional_live_gateway import (
                verify_settlement,
            )

            verify_settlement(payment)

    except ValidationError as exc:

        raise FinanceError(
            "Original settlement evidence rejected."
        ) from exc

    validate_provider_response(
        payment=payment,
        response=response,
    )

    fee_data = extract_provider_fees(
        provider=payment.provider,
        response=response,
    )

    return {
        "schema_version": 1,
        "division": division,
        "payment_id": payment.pk,
        "payment_reference": str(payment.reference),
        "invoice_id": payment.invoice_id,
        "provider": payment.provider,
        "environment": payment.environment,
        "provider_reference": payment.provider_reference,
        "checkout_reference": payment.checkout_reference,
        "currency": payment.currency,
        "gross_amount": str(payment.amount),
        "verified_at": payment.verified_at.isoformat(),
        "fee_data": fee_data,
        "allocation_authorized": False,
        "funds_availability_verified": False,
    }


@transaction.atomic
def capture_financial_evidence(*, payment, response):

    require(
        getattr(
            settings,
            "ACADEMY_FINANCIAL_EVIDENCE_CAPTURE_ENABLED",
            False,
        ),
        "Financial evidence capture is disabled.",
    )

    division, field, model = payment_model_context(
        payment
    )

    payment = model.objects.select_for_update().get(
        pk=payment.pk
    )

    snapshot = build_financial_snapshot(
        payment=payment,
        response=response,
    )

    fee_value = snapshot["fee_data"]["reported_fee"]

    reported_fee = (
        None
        if fee_value is None
        else money(fee_value)
    )

    existing = (
        PaymentFinancialEvidence.objects
        .select_for_update()
        .filter(**{field: payment})
        .first()
    )

    if existing:

        verify_evidence_signature(existing)

        require(
            existing.evidence == snapshot,
            "Existing financial evidence differs. "
            "Reconciliation required.",
        )

        return existing, False

    require(
        not PaymentFinancialEvidence.objects.filter(
            provider=payment.provider,
            environment=payment.environment,
            provider_reference=payment.provider_reference,
        ).exists(),
        "Provider transaction already captured.",
    )

    record = PaymentFinancialEvidence.objects.create(
        **{field: payment},
        provider=payment.provider,
        environment=payment.environment,
        provider_reference=payment.provider_reference,
        currency=payment.currency,
        gross_amount=payment.amount,
        reported_fee=reported_fee,
        processing_fee=None,
        distributable_amount=None,
        status="REVIEW",
        evidence=snapshot,
        evidence_digest=sign_evidence(snapshot),
        review_reason=(
            "Provider charges require reconciliation."
            if reported_fee is not None
            else "Provider fee information missing."
        ),
    )

    return record, True
