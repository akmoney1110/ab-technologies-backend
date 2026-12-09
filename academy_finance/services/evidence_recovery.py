from urllib.parse import quote

from django.conf import settings

from academy_finance.models import (
    PaymentFinancialEvidence,
)

from academy_finance.services.ledger import (
    FinanceError,
)

from academy_finance.services.settlement import (
    validate_settlement_identity,
)

from academy_finance.services.financial_evidence import (
    payment_model_context,
    build_financial_snapshot,
    capture_financial_evidence,
    verify_evidence_signature,
)


def fetch_provider_response(*, payment):

    division, field, model = payment_model_context(
        payment
    )

    payment = model.objects.get(pk=payment.pk)

    validate_settlement_identity(
        payment=payment
    )

    reference = quote(
        payment.checkout_reference,
        safe="",
    )

    if payment.provider == "PAYSTACK":

        endpoint = (
            "/transaction/verify/" + reference
        )

    elif payment.provider == "FLUTTERWAVE":

        endpoint = (
            "/transactions/verify_by_reference"
            "?tx_ref=" + reference
        )

    else:

        raise FinanceError(
            "Unsupported payment provider."
        )

    if division == "ACADEMIC":

        from learning.services.admission_gateway import (
            lookup_payment_confirmation,
        )

        response = lookup_payment_confirmation(
            payment,
            endpoint,
        )

    else:

        from learning.services.professional_live_gateway import (
            call,
            require_live,
        )

        require_live(payment.provider)

        response = call(
            payment.provider,
            "GET",
            endpoint,
            environment="LIVE",
        )

    if not isinstance(response, dict):

        raise FinanceError(
            "Provider confirmation unavailable."
        )

    return response


def recover_financial_evidence(
    *,
    payment,
    apply=False,
):

    division, field, model = payment_model_context(
        payment
    )

    payment = model.objects.get(pk=payment.pk)

    validate_settlement_identity(
        payment=payment
    )

    existing = (
        PaymentFinancialEvidence.objects
        .filter(**{field: payment})
        .first()
    )

    if existing:

        verify_evidence_signature(existing)

        return {
            "status": "ALREADY_CAPTURED",
            "division": division,
            "payment_id": payment.pk,
            "evidence_id": existing.pk,
        }

    if apply and not getattr(
        settings,
        "ACADEMY_FINANCIAL_EVIDENCE_CAPTURE_ENABLED",
        False,
    ):

        raise FinanceError(
            "Financial evidence capture is disabled."
        )

    response = fetch_provider_response(
        payment=payment
    )

    snapshot = build_financial_snapshot(
        payment=payment,
        response=response,
    )

    result = {
        "division": division,
        "payment_id": payment.pk,
        "provider": payment.provider,
        "currency": payment.currency,
        "gross_amount": str(payment.amount),
        "reported_fee": (
            snapshot["fee_data"]["reported_fee"]
        ),
        "processing_fee": None,
        "allocation_authorized": False,
    }

    if not apply:

        result["status"] = "PREVIEW"

        return result

    record, created = capture_financial_evidence(
        payment=payment,
        response=response,
    )

    result.update({
        "status": (
            "RECOVERED"
            if created
            else "ALREADY_CAPTURED"
        ),
        "evidence_id": record.pk,
        "reconciliation_status": record.status,
    })

    return result
