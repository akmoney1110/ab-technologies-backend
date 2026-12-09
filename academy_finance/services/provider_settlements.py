from urllib.parse import urlencode

from academy_finance.services.ledger import (
    FinanceError,
)

from learning.services.admission_gateway import call


def require(condition, message):
    if not condition:
        raise FinanceError(message)


def provider_get(*, provider, path):

    require(
        provider in ("PAYSTACK", "FLUTTERWAVE"),
        "Unsupported settlement provider.",
    )

    require(
        path.startswith("/")
        and not path.startswith("//"),
        "Invalid provider endpoint.",
    )

    response = call(
        provider,
        "GET",
        path,
        environment="LIVE",
    )

    require(
        isinstance(response, dict),
        "Invalid settlement response.",
    )

    if provider == "PAYSTACK":

        require(
            response.get("status") is True,
            "Paystack settlement request failed.",
        )

    else:

        require(
            response.get("status") == "success",
            "Flutterwave settlement request failed.",
        )

    return response


def list_settlements(*, provider, page=1):

    require(
        type(page) is int and page >= 1,
        "Invalid settlement page.",
    )

    if provider == "PAYSTACK":

        path = "/settlement?" + urlencode({
            "page": page,
            "perPage": 100,
        })

    elif provider == "FLUTTERWAVE":

        path = "/settlements?" + urlencode({
            "page": page,
        })

    else:

        raise FinanceError(
            "Unsupported settlement provider."
        )

    response = provider_get(
        provider=provider,
        path=path,
    )

    require(
        isinstance(response.get("data"), list),
        "Invalid settlement list.",
    )

    return response


def settlement_transactions(
    *,
    provider,
    settlement_id,
    page=1,
):

    settlement_id = str(settlement_id)

    require(
        settlement_id.isascii()
        and settlement_id.isdigit()
        and int(settlement_id) > 0,
        "Invalid settlement ID.",
    )

    require(
        type(page) is int and page >= 1,
        "Invalid transaction page.",
    )

    if provider == "PAYSTACK":

        path = (
            f"/settlement/{settlement_id}/transactions?"
            + urlencode({
                "page": page,
                "perPage": 100,
            })
        )

        response = provider_get(
            provider=provider,
            path=path,
        )

        rows = response.get("data")

    elif provider == "FLUTTERWAVE":

        path = (
            f"/settlements/{settlement_id}?"
            + urlencode({"page": page})
        )

        response = provider_get(
            provider=provider,
            path=path,
        )

        data = response.get("data")

        require(
            isinstance(data, dict),
            "Invalid Flutterwave settlement.",
        )

        require(
            str(data.get("id")) == settlement_id,
            "Settlement identity mismatch.",
        )

        rows = data.get("transactions")

    else:

        raise FinanceError(
            "Unsupported settlement provider."
        )

    require(
        isinstance(rows, list),
        "Invalid settlement transactions.",
    )

    return rows, response


def match_transaction(*, payment, rows):

    reference_field = (
        "reference"
        if payment.provider == "PAYSTACK"
        else "tx_ref"
    )

    matches = []

    for row in rows:

        require(
            isinstance(row, dict),
            "Invalid settlement transaction.",
        )

        id_matches = (
            str(row.get("id"))
            == str(payment.provider_reference)
        )

        reference_matches = (
            row.get(reference_field)
            == payment.checkout_reference
        )

        if not id_matches and not reference_matches:
            continue

        require(
            id_matches and reference_matches,
            "Settlement transaction identity conflict.",
        )

        require(
            row.get("currency") == payment.currency,
            "Settlement transaction currency mismatch.",
        )

        matches.append(row)

    require(
        len(matches) <= 1,
        "Duplicate settlement transaction.",
    )

    return matches[0] if matches else None
