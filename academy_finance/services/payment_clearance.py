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

    reference = allocation.provider_reference

    require(
        isinstance(reference, str) and bool(reference),
        "Missing payment reference."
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
        and data["id"] > 0,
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
