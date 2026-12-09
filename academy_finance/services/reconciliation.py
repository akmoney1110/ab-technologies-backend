from academy_finance.services.ledger import (
    FinanceError,
    money,
)

from academy_finance.services.financial_evidence import (
    verify_evidence_signature,
    payment_model_context,
)

from academy_finance.services.settlement import (
    validate_settlement_identity,
)


def require(condition, message):

    if not condition:
        raise FinanceError(message)


def validate_reconciliation_record(record):

    verify_evidence_signature(record)

    payment = (
        record.academic_payment
        or record.professional_payment
    )

    require(
        payment is not None,
        "Linked payment missing.",
    )

    identity = validate_settlement_identity(
        payment=payment
    )

    division, field, model = payment_model_context(
        payment
    )

    require(
        identity["identity_validated"],
        "Settlement identity rejected.",
    )

    expected = {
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
    }

    for key, value in expected.items():

        require(
            record.evidence.get(key) == value,
            f"Signed evidence mismatch: {key}",
        )

    require(
        record.gross_amount == payment.amount
        and record.currency == payment.currency
        and record.provider == payment.provider
        and record.environment == payment.environment
        and record.provider_reference
        == payment.provider_reference,
        "Financial evidence identity mismatch.",
    )

    fee_data = record.evidence.get("fee_data")

    require(
        isinstance(fee_data, dict),
        "Signed fee information missing.",
    )

    require(
        fee_data.get("provider") == payment.provider
        and fee_data.get("currency") == payment.currency,
        "Signed fee identity mismatch.",
    )

    require(
        money(fee_data.get("provider_amount"))
        == payment.amount,
        "Signed provider amount mismatch.",
    )

    signed_fee = fee_data.get("reported_fee")

    if signed_fee is None:

        require(
            record.reported_fee is None,
            "Reported fee mismatch.",
        )

    else:

        require(
            record.reported_fee == money(signed_fee)
            and record.reported_fee >= 0,
            "Reported fee mismatch.",
        )

    return payment, fee_data


def preview_reconciliation(*, record):

    payment, fee_data = validate_reconciliation_record(
        record
    )

    require(
        record.status in ("CAPTURED", "REVIEW"),
        "Record is not awaiting reconciliation.",
    )

    gross = money(record.gross_amount)

    reported = record.reported_fee

    hypothetical_net = None

    if reported is not None and 0 <= reported <= gross:

        hypothetical_net = gross - reported

    provider_settlement = fee_data.get(
        "amount_settled"
    )

    return {
        "evidence_id": record.pk,
        "payment_id": payment.pk,
        "provider": record.provider,
        "currency": record.currency,
        "gross_amount": str(gross),
        "reported_fee": (
            str(reported)
            if reported is not None
            else None
        ),
        "merchant_fee": fee_data.get(
            "merchant_fee"
        ),
        "charged_amount": fee_data.get(
            "charged_amount"
        ),
        "provider_reported_settlement": (
            provider_settlement
        ),
        "hypothetical_net": (
            str(hypothetical_net)
            if hypothetical_net is not None
            else None
        ),
        "confirmed_processing_fee": None,
        "confirmed_distributable_amount": None,
        "settlement_report_required": True,
        "allocation_authorized": False,
        "withdrawal_authorized": False,
        "status": "AWAITING_RECONCILIATION",
    }


# FTA_SETTLEMENT_DISCREPANCY_V1

def analyze_settlement(*, record):

    payment, fee_data = validate_reconciliation_record(
        record
    )

    gross = money(record.gross_amount)

    reported_fee = record.reported_fee

    settlement_value = fee_data.get(
        "amount_settled"
    )

    result = {
        "evidence_id": record.pk,
        "payment_id": payment.pk,
        "provider": record.provider,
        "currency": record.currency,
        "gross_amount": str(gross),
        "reported_fee": (
            str(reported_fee)
            if reported_fee is not None
            else None
        ),
        "reported_settlement": None,
        "effective_deduction": None,
        "unexplained_difference": None,
        "confirmed_processing_fee": None,
        "confirmed_net_revenue": None,
        "allocation_authorized": False,
        "withdrawal_authorized": False,
        "settlement_report_required": True,
    }

    if settlement_value is None:

        result["status"] = (
            "SETTLEMENT_REPORT_REQUIRED"
        )

        return result

    settlement = money(settlement_value)

    require(
        0 <= settlement <= gross,
        "Invalid provider settlement amount.",
    )

    deduction = gross - settlement

    result.update({
        "reported_settlement": str(settlement),
        "effective_deduction": str(deduction),
    })

    if reported_fee is None:

        result["status"] = "FEE_INFORMATION_MISSING"

        return result

    difference = deduction - reported_fee

    result["unexplained_difference"] = str(
        difference
    )

    if difference != 0:

        result["status"] = "DEDUCTION_DISCREPANCY"

    else:

        result["status"] = "AWAITING_SETTLEMENT_CONFIRMATION"

    return result
