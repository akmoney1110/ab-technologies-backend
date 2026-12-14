"""Official teacher commission maturity policy."""

from datetime import timedelta

from django.utils import timezone

from academy_finance.models import LedgerEntry
from .ledger import FinanceError


TEACHER_HOLD_DAYS = 14


def teacher_release_date(*, wallet, amount, event_key, allocation):
    credit = LedgerEntry.objects.filter(
        wallet=wallet,
        event_key=f"{event_key}:0",
        bucket="PENDING",
        amount=amount,
        source_reference=str(allocation.reference),
    ).first()

    if credit is None or credit.amount <= 0:
        raise FinanceError(
            "Original funded teacher credit not found."
        )

    return credit.created_at + timedelta(days=TEACHER_HOLD_DAYS)


def teacher_maturity(*, wallet, amount, event_key, allocation):
    release_at = teacher_release_date(
        wallet=wallet,
        amount=amount,
        event_key=event_key,
        allocation=allocation,
    )

    return {
        "release_at": release_at,
        "matured": timezone.now() >= release_at,
    }


def require_teacher_maturity(**kwargs):
    require_teacher_payment_permission(
        wallet=kwargs["wallet"],
        event_key=kwargs["event_key"],
    )

    result = teacher_maturity(**kwargs)

    if not result["matured"]:
        raise FinanceError(
            "Teacher commission is within its 14-day holding period."
        )

    return result["release_at"]


def require_teacher_payment_permission(*, wallet, event_key):
    from .financial_control import restriction, earning_state

    if wallet.kind != "TEACHER" or wallet.environment != "LIVE":
        raise FinanceError("LIVE teacher wallet required.")

    if not wallet.is_active:
        raise FinanceError("Teacher wallet is inactive.")

    if not wallet.owner.is_active or wallet.owner.role != "TEACHER":
        raise FinanceError("Active teacher required.")

    r = restriction(wallet)

    if r and (r.hold_pending or r.block_withdrawals):
        raise FinanceError("Teacher payments suspended by Director.")

    key = event_key.removesuffix(":credit")
    held, reversed_amount = earning_state(wallet, key)

    if held or reversed_amount:
        raise FinanceError("Teacher earning is financially restricted.")
