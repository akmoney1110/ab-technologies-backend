from urllib.parse import quote

from .ledger import FinanceError
from .paystack_bank_service import _call


def require(condition, message):
    if not condition:
        raise FinanceError(message)


def inspect_refunds(allocation):
    require(
        allocation.environment == "LIVE"
        and allocation.provider == "PAYSTACK"
        and allocation.currency == "NGN",
        "LIVE Paystack NGN allocation required."
    )

    reference = allocation.provider_reference

    payment = _call(
        "GET",
        "/transaction/verify/" + quote(reference, safe=""),
        environment="LIVE"
    )

    require(
        isinstance(payment, dict)
        and payment.get("domain") == "live"
        and payment.get("reference") == reference
        and payment.get("currency") == "NGN"
        and payment.get("amount")
            == int(allocation.gross_amount * 100),
        "Payment identity mismatch."
    )

    transaction_id = payment.get("id")

    require(
        type(transaction_id) is int
        and transaction_id > 0,
        "Invalid transaction ID."
    )

    refunds = {}

    for page in range(1, 101):
        rows = _call(
            "GET",
            "/refund",
            environment="LIVE",
            params={
                "transaction": str(transaction_id),
                "perPage": 50,
                "page": page,
            }
        )

        require(
            isinstance(rows, list),
            "Invalid refund response."
        )

        if not rows:
            break

        for row in rows:
            require(
                isinstance(row, dict)
                and type(row.get("id")) is int
                and row.get("id") > 0
                and row.get("transaction") == transaction_id
                and row.get("domain") == "live"
                and row.get("currency") == "NGN",
                "Refund identity mismatch."
            )

            refund_id = row["id"]

            require(
                refund_id not in refunds,
                "Duplicate refund or pagination error."
            )

            detail = _call(
                "GET",
                f"/refund/{refund_id}",
                environment="LIVE"
            )

            require(
                isinstance(detail, dict)
                and detail.get("id") == refund_id
                and detail.get("transaction") == transaction_id
                and detail.get("domain") == "live"
                and detail.get("currency") == "NGN",
                "Refund detail mismatch."
            )

            amount = detail.get("amount")
            status = detail.get("status")
            deducted = detail.get("deducted_amount")

            require(
                type(amount) is int
                and 0 < amount <= payment["amount"],
                "Invalid refund amount."
            )

            require(
                status in (
                    "pending",
                    "processing",
                    "needs-attention",
                    "failed",
                    "processed",
                ),
                "Unknown refund status."
            )

            refunds[refund_id] = {
                "refund_id": refund_id,
                "amount_minor": amount,
                "deducted_minor": deducted,
                "status": status,
                "dispute_id": detail.get("dispute"),
                "refunded_at": detail.get("refunded_at"),
            }

    else:
        raise FinanceError(
            "Refund pagination limit exceeded."
        )

    processed = sum(
        row["amount_minor"]
        for row in refunds.values()
        if row["status"] == "processed"
    )

    require(
        processed <= payment["amount"],
        "Refund total exceeds original payment."
    )

    return {
        "allocation_id": allocation.pk,
        "transaction_id": transaction_id,
        "payment_status": payment.get("status"),
        "gross_minor": payment["amount"],
        "processed_refund_minor": processed,
        "refunds": list(refunds.values()),
        "accounting_authorized": False,
    }
