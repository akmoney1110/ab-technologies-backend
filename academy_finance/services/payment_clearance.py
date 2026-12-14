from urllib.parse import quote

from .ledger import FinanceError
from .paystack_bank_service import _call


def require(condition, message):
    if not condition:
        raise FinanceError(message)


def verify_payment(allocation):
    require(
        allocation.environment == "LIVE",
        "LIVE allocation required."
    )

    require(
        allocation.provider == "PAYSTACK"
        and allocation.currency == "NGN",
        "Unsupported payment provider or currency."
    )

    payment = allocation.academic_payment or allocation.professional_payment

    require(
        payment is not None,
        "Missing original payment."
    )

    provider_id = str(allocation.provider_reference)

    require(
        provider_id.isdigit()
        and int(provider_id) > 0
        and str(payment.provider_reference) == provider_id,
        "Provider transaction identity mismatch."
    )

    reference = payment.checkout_reference

    require(
        isinstance(reference, str) and bool(reference),
        "Missing checkout reference."
    )

    require(
        payment.provider == "PAYSTACK"
        and payment.environment == "LIVE"
        and payment.status == "VERIFIED"
        and payment.currency == allocation.currency
        and payment.amount == allocation.gross_amount,
        "Original payment identity mismatch."
    )

    data = _call(
        "GET",
        "/transaction/verify/" + quote(reference, safe=""),
        environment="LIVE"
    )

    require(
        isinstance(data, dict),
        "Invalid transaction verification response."
    )

    require(
        data.get("status") == "success"
        and data.get("domain") == "live"
        and data.get("reference") == reference
        and data.get("currency") == allocation.currency
        and data.get("amount") == int(
            allocation.gross_amount * 100
        ),
        "Payment verification mismatch."
    )

    require(
        type(data.get("id")) is int
        and data["id"] == int(provider_id),
        "Missing provider transaction ID."
    )

    return data


def check_refunds(transaction_id):
    refunds = _call(
        "GET",
        "/refund",
        environment="LIVE",
        params={
            "transaction": str(transaction_id),
            "perPage": 100,
            "page": 1,
        }
    )

    require(
        isinstance(refunds, list),
        "Invalid refund verification response."
    )

    require(
        not refunds,
        "Refund record detected. Manual review required."
    )


def check_disputes(transaction_id):
    disputes = _call(
        "GET",
        "/dispute",
        environment="LIVE",
        params={
            "transaction": str(transaction_id),
            "perPage": 100,
            "page": 1,
        }
    )

    require(
        isinstance(disputes, list),
        "Invalid dispute verification response."
    )

    require(
        not disputes,
        "Dispute detected. Manual review required."
    )


def authorize_earning_release(allocation):
    if allocation.provider == "FLUTTERWAVE" and allocation.currency == "USD":
        from .usd_clearance import authorize_usd
        return authorize_usd(allocation)
    data = verify_payment(allocation)

    check_refunds(data["id"])
    check_disputes(data["id"])

    return True
