from decimal import Decimal

from academy_finance.services.ledger import (
    FinanceError,
    money,
)


def optional_major_amount(value):

    if value is None:
        return None

    if isinstance(value, bool):
        raise FinanceError("Invalid monetary value.")

    amount = money(value)

    if amount < 0:
        raise FinanceError("Negative provider amount.")

    return amount


def optional_minor_amount(value):

    if value is None:
        return None

    if type(value) is not int or value < 0:

        raise FinanceError(
            "Invalid provider minor-unit amount."
        )

    return money(
        Decimal(value) / Decimal("100")
    )


def as_string(value):

    return None if value is None else str(value)


def extract_provider_fees(*, provider, response):

    if not isinstance(response, dict):
        raise FinanceError("Invalid provider response.")

    data = response.get("data")

    if not isinstance(data, dict):
        raise FinanceError("Invalid provider data.")

    if provider == "PAYSTACK":

        if (
            response.get("status") is not True
            or data.get("status") != "success"
        ):
            raise FinanceError(
                "Successful Paystack response required."
            )

        reported_fee = optional_minor_amount(
            data.get("fees")
        )

        return {
            "provider": provider,
            "reported_fee": as_string(reported_fee),
            "reported_fee_field": "fees",
            "reported_fee_unit": "MINOR",
            "provider_amount": as_string(
                optional_minor_amount(
                    data.get("amount")
                )
            ),
            "currency": data.get("currency"),
            "processing_fee": None,
            "reconciliation_required": True,
        }

    if provider == "FLUTTERWAVE":

        if (
            response.get("status") != "success"
            or data.get("status") != "successful"
        ):
            raise FinanceError(
                "Successful Flutterwave response required."
            )

        app_fee = optional_major_amount(
            data.get("app_fee")
        )

        merchant_fee = optional_major_amount(
            data.get("merchant_fee")
        )

        charged_amount = optional_major_amount(
            data.get("charged_amount")
        )

        settlement_amount = optional_major_amount(
            data.get("amount_settled")
        )

        return {
            "provider": provider,
            "reported_fee": as_string(app_fee),
            "reported_fee_field": "app_fee",
            "reported_fee_unit": "MAJOR",
            "merchant_fee": as_string(merchant_fee),
            "charged_amount": as_string(charged_amount),
            "amount_settled": as_string(settlement_amount),
            "provider_amount": as_string(
                optional_major_amount(
                    data.get("amount")
                )
            ),
            "currency": data.get("currency"),
            "processing_fee": None,
            "reconciliation_required": True,
        }

    raise FinanceError("Unsupported payment provider.")
