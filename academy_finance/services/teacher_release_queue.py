"""Automatic teacher earnings maturity queue."""

from datetime import timedelta

from django.db.models import Q
from django.utils import timezone

from academy_finance.models import (
    AcademicTermEntitlement,
    CommissionEarning,
    FinanceWallet,
)

from .financial_control import restriction, earning_state
from .teacher_maturity import teacher_maturity


def eligible(wallet, key):
    if not wallet.is_active:
        return False

    if not wallet.owner.is_active or wallet.owner.role != "TEACHER":
        return False

    r = restriction(wallet)

    if r and (r.hold_pending or r.block_withdrawals):
        return False

    held, reversed_amount = earning_state(wallet, key)

    return not held and not reversed_amount


def academic_due_ids():
    cutoff = timezone.now() - timedelta(days=14)

    rows = AcademicTermEntitlement.objects.filter(
        environment="LIVE",
        currency__in=("NGN", "USD"),
        status__in=("PENDING_FULFILLMENT", "FULFILLED"),
        teacher__isnull=False,
        created_at__lte=cutoff,
    ).select_related("allocation", "teacher")

    for row in rows.iterator(chunk_size=100):
        wallet = FinanceWallet.objects.get(
            owner_id=row.teacher_id,
            kind="TEACHER",
            currency=row.currency,
            environment="LIVE",
        )

        key = f"term:{row.pk}"

        if not eligible(wallet, key):
            continue

        if row.amount == 0:
            yield row.pk
            continue

        maturity = teacher_maturity(
            wallet=wallet,
            amount=row.amount,
            event_key=f"{key}:credit",
            allocation=row.allocation,
        )

        if maturity["matured"]:
            yield row.pk


def professional_due_ids():
    cutoff = timezone.now() - timedelta(days=14)

    rows = CommissionEarning.objects.filter(
        wallet__kind="TEACHER",
        wallet__environment="LIVE",
        wallet__currency__in=("NGN", "USD"),
        allocation__professional_payment__isnull=False,
        status="PENDING",
        created_at__lte=cutoff,
    ).select_related("wallet__owner", "allocation")

    for row in rows.iterator(chunk_size=100):
        key = f"earning:{row.reference}"

        if not eligible(row.wallet, key):
            continue

        maturity = teacher_maturity(
            wallet=row.wallet,
            amount=row.amount,
            event_key=f"{key}:credit",
            allocation=row.allocation,
        )

        if maturity["matured"]:
            yield row.pk
