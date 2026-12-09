from decimal import Decimal

from .ledger import FinanceError, money


def calculate_recovery_targets(
    *,
    original_gross,
    original_net,
    confirmed_refund,
    entitlements
):
    gross = money(original_gross)
    net = money(original_net)
    refund = money(confirmed_refund)

    if not (
        gross > 0
        and 0 <= net <= gross
        and 0 < refund <= gross
    ):
        raise FinanceError("Invalid recovery amounts.")

    rows = {}

    for reference, amount in entitlements:
        if reference in rows:
            raise FinanceError("Duplicate entitlement.")

        amount = money(amount)

        if amount < 0:
            raise FinanceError("Invalid entitlement amount.")

        rows[reference] = int(amount * 100)

    net_minor = int(net * 100)
    gross_minor = int(gross * 100)
    refund_minor = int(refund * 100)

    if sum(rows.values()) != net_minor:
        raise FinanceError(
            "Original allocation conservation failed."
        )

    target = net_minor * refund_minor // gross_minor

    if not net_minor:
        return {
            "commission_recovery": Decimal("0.00"),
            "items": {},
            "accounting_authorized": False,
        }

    amounts = {}
    remainders = []

    for reference, original in rows.items():
        quotient, remainder = divmod(
            original * target,
            net_minor
        )

        amounts[reference] = quotient
        remainders.append((reference, remainder))

    remaining = target - sum(amounts.values())

    ranked = sorted(
        remainders,
        key=lambda row: (-row[1], row[0])
    )

    for reference, _ in ranked[:remaining]:
        amounts[reference] += 1

    if sum(amounts.values()) != target:
        raise FinanceError(
            "Recovery conservation failed."
        )

    return {
        "commission_recovery": Decimal(target) / 100,
        "items": {
            reference: Decimal(amount) / 100
            for reference, amount in amounts.items()
        },
        "accounting_authorized": False,
    }
