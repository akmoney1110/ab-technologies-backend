from decimal import Decimal, InvalidOperation

from django.db import transaction
from django.db.models import Sum

from academy_finance.models import (
    FinanceWallet,
    LedgerEntry,
)


ZERO = Decimal("0.00")
CENT = Decimal("0.01")

BUCKETS = (
    "PENDING",
    "AVAILABLE",
    "RESERVED",
    "PAID",
)

MAX_AMOUNT = Decimal("9999999999999999.99")


class FinanceError(Exception):
    pass


class InsufficientFunds(FinanceError):
    pass


class DuplicateFinancialEvent(FinanceError):
    pass


def money(value):
    try:
        amount = Decimal(str(value))

        if not amount.is_finite():
            raise FinanceError("Invalid financial amount.")

        if abs(amount) > MAX_AMOUNT:
            raise FinanceError("Amount exceeds supported limit.")

        rounded = amount.quantize(CENT)

        if rounded != amount:
            raise FinanceError(
                "Amount must not exceed two decimal places."
            )

        return rounded

    except (InvalidOperation, ValueError, TypeError):
        raise FinanceError("Invalid financial amount.")


def positive_money(value):
    amount = money(value)

    if amount <= ZERO:
        raise FinanceError("Amount must be positive.")

    return amount


def wallet_balances(wallet):
    balances = {
        bucket: ZERO
        for bucket in BUCKETS
    }

    rows = (
        LedgerEntry.objects
        .filter(wallet=wallet)
        .values("bucket")
        .annotate(total=Sum("amount"))
    )

    for row in rows:
        bucket = row["bucket"]

        if bucket not in balances:
            raise FinanceError(
                "Unknown financial ledger bucket."
            )

        balances[bucket] = row["total"] or ZERO

    return balances


def wallet_summary(wallet):
    balances = wallet_balances(wallet)

    from .financial_control import restriction
    r = restriction(wallet)
    frozen = min(balances['AVAILABLE'], r.frozen_amount) if r else ZERO
    if r and r.block_withdrawals:
        frozen = balances['AVAILABLE']
    return {
        "frozen_available": str(frozen),
        "withdrawable": str(balances['AVAILABLE'] - frozen),
        "pending_on_hold": bool(r and r.hold_pending),
        "financially_suspended": bool(r and r.block_withdrawals),
        "reference": str(wallet.reference),
        "kind": wallet.kind,
        "currency": wallet.currency,
        "environment": wallet.environment,
        "pending": str(balances["PENDING"]),
        "available": str(balances["AVAILABLE"]),
        "reserved": str(balances["RESERVED"]),
        "withdrawn": str(balances["PAID"]),
        "current_balance": str(
            balances["PENDING"]
            + balances["AVAILABLE"]
            + balances["RESERVED"]
        ),
        "withdrawals_enabled": wallet.withdrawals_enabled and not (r and r.block_withdrawals),
        "is_active": wallet.is_active,
    }


def get_wallet(
    *,
    owner,
    kind,
    currency,
    environment="TEST"
):
    if currency not in ("NGN", "USD"):
        raise FinanceError("Unsupported currency.")

    if environment not in ("TEST", "LIVE"):
        raise FinanceError("Unsupported environment.")

    if kind not in ("REFERRAL", "TEACHER", "ACADEMY"):
        raise FinanceError("Unsupported wallet type.")

    if kind == "ACADEMY" and owner is not None:
        raise FinanceError(
            "Institutional wallet cannot have a personal owner."
        )

    if kind != "ACADEMY" and owner is None:
        raise FinanceError("Personal wallet requires an owner.")

    wallet, _ = FinanceWallet.objects.get_or_create(
        owner=owner,
        kind=kind,
        currency=currency,
        environment=environment,
        defaults={
            "is_active": True,
            # FTA_AUTOMATIC_WALLET_ELIGIBILITY_V1
            "withdrawals_enabled": (
                environment == "LIVE"
                and currency == "NGN"
                and (kind == "ACADEMY" or (owner is not None
                and owner.is_active
                and getattr(owner, "is_email_verified", False)
                and (
                    (
                        kind == "TEACHER"
                        and owner.role == "TEACHER"
                    )
                    or (
                        kind == "REFERRAL"
                        and owner.role == "REFERRAL_PARTNER"
                    )
                )))
            ),
        }
    )

    return wallet


def _validate_text(value, field, limit=255):
    if not isinstance(value, str):
        raise FinanceError(f"Invalid {field}.")

    if not value.strip() or len(value) > limit:
        raise FinanceError(f"Invalid {field}.")

    return value


@transaction.atomic
def _post_entries(
    *,
    wallet_id,
    event_key,
    source_reference,
    description,
    entries,
    metadata=None,
    allow_inactive=False,
):
    event_key = _validate_text(
        event_key, "event key", 220
    )

    source_reference = _validate_text(
        source_reference, "source reference"
    )

    description = _validate_text(
        description, "description"
    )

    wallet = FinanceWallet.objects.select_for_update().get(
        pk=wallet_id
    )

    normalized = []

    for bucket, amount in entries:

        if bucket not in BUCKETS:
            raise FinanceError("Invalid ledger bucket.")

        amount = money(amount)

        if amount == ZERO:
            raise FinanceError("Zero ledger entry prohibited.")

        normalized.append((bucket, amount))

    if not normalized:
        raise FinanceError("No ledger entries supplied.")

    expected_keys = [
        f"{event_key}:{index}"
        for index in range(len(normalized))
    ]

    existing = {
        row.event_key: row
        for row in LedgerEntry.objects.filter(
            event_key__startswith=event_key + ":"
        )
    }

    if existing:

        if set(existing) != set(expected_keys):
            raise DuplicateFinancialEvent(
                "Incomplete or conflicting financial event."
            )

        for key, (bucket, amount) in zip(
            expected_keys, normalized
        ):
            row = existing[key]

            if (
                row.wallet_id != wallet.pk
                or row.bucket != bucket
                or row.amount != amount
                or row.source_reference != source_reference
                or row.description != description
                or row.metadata != (metadata or {})
            ):
                raise DuplicateFinancialEvent(
                    "Financial event conflicts with existing record."
                )

        return [existing[key] for key in expected_keys]

    if not wallet.is_active and not allow_inactive:
        raise FinanceError("Wallet is inactive.")

    balances = wallet_balances(wallet)
    from .financial_control import restriction
    from .financial_control import guard_earning_release
    if any(b=='PENDING' and a<ZERO for b,a in normalized) and any(b=='AVAILABLE' and a>ZERO for b,a in normalized):
        guard_earning_release(wallet,event_key)
    r = restriction(wallet)
    if r:
        delta = {b: sum((a for k,a in normalized if k == b), ZERO) for b in BUCKETS}
        if delta['PENDING'] < ZERO and delta['AVAILABLE'] > ZERO and r.hold_pending:
            raise FinanceError('Pending earnings are on financial hold.')
        if delta['RESERVED'] > ZERO and delta['AVAILABLE'] < ZERO:
            if r.block_withdrawals or balances['AVAILABLE'] + delta['AVAILABLE'] < r.frozen_amount:
                raise FinanceError('Withdrawal exceeds unrestricted funds.')

    for bucket, amount in normalized:
        balances[bucket] += amount

    for bucket, balance in balances.items():

        if balance < ZERO:
            raise InsufficientFunds(
                f"Insufficient {bucket.lower()} balance."
            )

        if balance > MAX_AMOUNT:
            raise FinanceError(
                "Wallet balance exceeds supported limit."
            )

    created = []

    for key, (bucket, amount) in zip(
        expected_keys, normalized
    ):
        row = LedgerEntry.objects.create(
            wallet=wallet,
            event_key=key,
            bucket=bucket,
            amount=amount,
            description=description,
            source_reference=source_reference,
            metadata=metadata or {},
        )

        created.append(row)

    return created


def credit_pending(
    *,
    wallet_id,
    amount,
    event_key,
    source_reference,
    description,
    metadata=None
):
    amount = positive_money(amount)

    return _post_entries(
        wallet_id=wallet_id,
        event_key=event_key,
        source_reference=source_reference,
        description=description,
        entries=[("PENDING", amount)],
        metadata=metadata,
    )


def _move(
    *,
    wallet_id,
    amount,
    source_bucket,
    destination_bucket,
    event_key,
    source_reference,
    description,
    allow_inactive=False
):
    amount = positive_money(amount)

    return _post_entries(
        wallet_id=wallet_id,
        event_key=event_key,
        source_reference=source_reference,
        description=description,
        entries=[
            (source_bucket, -amount),
            (destination_bucket, amount),
        ],
        allow_inactive=allow_inactive,
    )


def release_pending(**kwargs):
    return _move(
        source_bucket="PENDING",
        destination_bucket="AVAILABLE",
        **kwargs
    )


def reserve_withdrawal(**kwargs):
    return _move(
        source_bucket="AVAILABLE",
        destination_bucket="RESERVED",
        **kwargs
    )


def complete_withdrawal(**kwargs):
    return _move(
        source_bucket="RESERVED",
        destination_bucket="PAID",
        allow_inactive=True,
        **kwargs
    )


def restore_failed_withdrawal(**kwargs):
    return _move(
        source_bucket="RESERVED",
        destination_bucket="AVAILABLE",
        allow_inactive=True,
        **kwargs
    )


def restore_reversed_withdrawal(**kwargs):
    return _move(
        source_bucket="PAID",
        destination_bucket="AVAILABLE",
        allow_inactive=True,
        **kwargs
    )
