"""Director-authorized early release of funded LIVE earnings."""

from django.db import transaction
from django.utils import timezone

from academy_finance.models import (
    FinanceWallet,
    CommissionEarning,
    AcademicTermEntitlement,
    FinancialControlEvent,
)

from .ledger import FinanceError, wallet_balances
from .referrals import require_director
from .financial_control import restriction, earning_state
from .teacher_maturity import teacher_release_date
from .live_earning_release import (
    release_live_earning,
    release_live_term,
)


def require(condition, message):
    if not condition:
        raise FinanceError(message)


@transaction.atomic
def fast_track_earning(
    *, director, wallet_id, earning_type,
    earning_id, reason
):
    require_director(director)

    require(
        director.role == "SUPER_ADMIN",
        "Director authorization required."
    )

    require(
        isinstance(reason, str)
        and 10 <= len(reason.strip()) <= 4000,
        "Documented authorization reason required."
    )

    require(
        earning_type in ("term", "commission"),
        "Invalid earning type."
    )

    model = (
        AcademicTermEntitlement
        if earning_type == "term"
        else CommissionEarning
    )

    row = model.objects.select_for_update().filter(
        pk=earning_id
    ).first()

    require(row is not None, "Earning not found.")

    wallet = FinanceWallet.objects.select_for_update().filter(
        pk=wallet_id,
        environment="LIVE",
        currency__in=("NGN", "USD"),
        kind__in=("TEACHER", "REFERRAL"),
        is_active=True,
    ).first()

    require(wallet is not None, "Eligible wallet not found.")
    require(wallet.owner.is_active, "Inactive beneficiary.")

    if earning_type == "term":
        require(
            wallet.kind == "TEACHER"
            and row.teacher_id == wallet.owner_id
            and row.currency == wallet.currency
            and row.environment == wallet.environment,
            "Entitlement does not belong to this wallet."
        )
        key = f"term:{row.pk}"
        pending = ("PENDING_FULFILLMENT", "FULFILLED")
    else:
        require(
            row.wallet_id == wallet.pk,
            "Earning does not belong to this wallet."
        )
        key = f"earning:{row.reference}"
        pending = ("PENDING",)

    require(
        row.status in pending,
        "Only pending earnings may be fast-tracked."
    )

    require(row.amount > 0, "Positive funded earning required.")

    r = restriction(wallet)

    require(
        not r or not (
            r.hold_pending
            or r.block_withdrawals
            or r.frozen_amount > 0
        ),
        "Wallet is financially restricted."
    )

    held, reversed_amount = earning_state(wallet, key)

    require(
        not held and not reversed_amount,
        "Earning is held or reversed."
    )

    if wallet.kind == "TEACHER":
        due = teacher_release_date(
            wallet=wallet,
            amount=row.amount,
            event_key=key + ":credit",
            allocation=row.allocation,
        )
    else:
        due = row.release_after

    require(due is not None, "Original maturity date missing.")

    require(
        due > timezone.now(),
        "Earning is already mature; use normal release."
    )

    before = wallet_balances(wallet)

    if earning_type == "term":
        released = release_live_term(
            entitlement_id=row.pk,
            director=director,
            early_release=True,
        )
    else:
        released = release_live_earning(
            earning_id=row.pk,
            director=director,
            early_release=True,
        )

    after = wallet_balances(wallet)

    require(
        released.status == "AVAILABLE"
        and after["PENDING"] == before["PENDING"] - row.amount
        and after["AVAILABLE"] == before["AVAILABLE"] + row.amount
        and after["RESERVED"] == before["RESERVED"]
        and after["PAID"] == before["PAID"],
        "Fast-track ledger verification failed."
    )

    event = FinancialControlEvent.objects.create(
        wallet=wallet,
        actor=director,
        action="FAST_TRACK_EARNING",
        reason=reason.strip(),
        evidence={
            "earning_key": key,
            "earning_id": str(row.pk),
            "earning_type": earning_type,
            "amount": str(row.amount),
            "currency": wallet.currency,
            "original_release_at": due.isoformat(),
            "released_at": released.released_at.isoformat(),
            "before": {k: str(v) for k, v in before.items()},
            "after": {k: str(v) for k, v in after.items()},
        },
    )

    return {
        "ok": True,
        "status": "AVAILABLE",
        "amount": str(row.amount),
        "currency": wallet.currency,
        "audit_id": event.pk,
    }


@transaction.atomic
def fast_track_batch(*, director, wallet_id, earnings, reason):
    require_director(director)

    require(
        director.role == "SUPER_ADMIN",
        "Director authorization required."
    )

    require(
        isinstance(earnings, list)
        and 1 <= len(earnings) <= 100,
        "Select between 1 and 100 earnings."
    )

    require(
        isinstance(reason, str)
        and 10 <= len(reason.strip()) <= 4000,
        "Documented authorization reason required."
    )

    selected = set()

    for item in earnings:
        require(isinstance(item, dict), "Invalid earning selection.")

        kind = item.get("type")
        pk = item.get("id")

        require(
            kind in ("term", "commission"),
            "Invalid earning type."
        )

        require(
            type(pk) is int and pk > 0,
            "Invalid earning ID."
        )

        require(
            (kind, pk) not in selected,
            "Duplicate earning selection."
        )

        selected.add((kind, pk))

    # Lock earning records before acquiring the wallet lock.
    # This preserves the official release service lock order.
    for kind, pk in sorted(selected):
        model = (
            AcademicTermEntitlement
            if kind == "term"
            else CommissionEarning
        )

        row = model.objects.select_for_update().filter(pk=pk).first()

        require(row is not None, "Selected earning not found.")

    results = []

    for kind, pk in sorted(selected):
        result = fast_track_earning(
            director=director,
            wallet_id=wallet_id,
            earning_type=kind,
            earning_id=pk,
            reason=reason,
        )

        results.append(result)

    from decimal import Decimal

    total = sum(
        (Decimal(x["amount"]) for x in results),
        Decimal("0.00")
    )

    return {
        "ok": True,
        "status": "AVAILABLE",
        "count": len(results),
        "amount": str(total),
        "currency": results[0]["currency"],
        "audit_ids": [x["audit_id"] for x in results],
    }


def fast_track_preview(wallet, row, kind):
    """Read-only eligibility preview; never authorizes release."""

    if row.amount <= 0:
        return False, None

    statuses = (
        ("PENDING_FULFILLMENT", "FULFILLED")
        if kind == "term"
        else ("PENDING",)
    )

    if row.status not in statuses:
        return False, None

    try:
        key = (
            f"term:{row.pk}"
            if kind == "term"
            else f"earning:{row.reference}"
        )

        if wallet.kind == "TEACHER":
            due = teacher_release_date(
                wallet=wallet,
                amount=row.amount,
                event_key=key + ":credit",
                allocation=row.allocation,
            )
        else:
            due = row.release_after

        r = restriction(wallet)
        held, reversed_amount = earning_state(wallet, key)

        eligible = bool(
            wallet.is_active
            and wallet.owner.is_active
            and due
            and due > timezone.now()
            and not held
            and not reversed_amount
            and not (
                r and (
                    r.hold_pending
                    or r.block_withdrawals
                    or r.frozen_amount > 0
                )
            )
        )

        return eligible, due.isoformat() if due else None

    except FinanceError:
        return False, None
