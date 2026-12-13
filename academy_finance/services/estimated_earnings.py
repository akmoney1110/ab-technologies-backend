import logging
from decimal import Decimal

from django.db.models import Exists, OuterRef, Q
from django.core.exceptions import ValidationError

from academy_finance.models import (
    PaymentFinancialEvidence,
    RevenueAllocation,
)

from academy_finance.services.ledger import (
    FinanceError,
    money,
)

from academy_finance.services.live_allocation import (
    preview_unsettled_revenue,
)

logger = logging.getLogger(__name__)
ZERO = Decimal("0.00")


def wallet_estimates(wallet):
    result = {
        "estimated_earnings": "0.00",
        "estimated_transactions": [],
        "estimation_complete": True,
    }

    if not wallet.is_active:
        return result

    if wallet.environment != "LIVE" or wallet.currency not in ("NGN", "USD"):
        return result

    academic_allocations = RevenueAllocation.objects.filter(
        academic_payment_id=OuterRef("academic_payment_id"),
        academic_payment_id__isnull=False,
    )

    professional_allocations = RevenueAllocation.objects.filter(
        professional_payment_id=OuterRef("professional_payment_id"),
        professional_payment_id__isnull=False,
    )

    records = PaymentFinancialEvidence.objects.filter(
        environment="LIVE",
        currency=wallet.currency,
        status__in=["REVIEW", "CAPTURED"],
        reported_fee__isnull=False,
    ).annotate(
        academic_allocated=Exists(academic_allocations),
        professional_allocated=Exists(professional_allocations),
    ).filter(
        academic_allocated=False,
        professional_allocated=False,
    )

    if wallet.kind == "REFERRAL":
        suffix = (
            "__invoice__application__applicant"
            "__academy_referral_attribution__partner__user_id"
        )

        academic_lookup = "academic_payment" + suffix
        professional_lookup = "professional_payment" + suffix

        records = records.filter(
            Q(**{academic_lookup: wallet.owner_id})
            | Q(**{professional_lookup: wallet.owner_id})
        )

    total = ZERO
    rows = []

    for record in records.order_by("-pk").iterator(chunk_size=100):
        try:
            preview = preview_unsettled_revenue(
                evidence_id=record.pk
            )

            if preview.get("status") != "ESTIMATED":
                continue

            amount = ZERO

            if wallet.kind == "ACADEMY":
                amount = money(preview["academy_amount"])

            elif wallet.kind == "REFERRAL":
                if preview["referral_owner_id"] == wallet.owner_id:
                    amount = money(preview["referral_amount"])

            elif wallet.kind == "TEACHER":
                amount = sum(
                    (
                        money(item["amount"])
                        for item in preview["teacher_allocations"]
                        if item["teacher_id"] == wallet.owner_id
                    ),
                    ZERO,
                )

            if amount <= ZERO:
                continue

            total += amount

            if len(rows) < 20:
                rows.append({
                    "reference": f"estimate-{record.pk}",
                    "amount": str(amount),
                    "description": (
                        "Estimated institutional revenue"
                        if wallet.kind == "ACADEMY"
                        else "Estimated tuition commission"
                    ),
                    "status": "AWAITING_SETTLEMENT",
                    "created_at": record.captured_at,
                    "released_at": None,
                })

        except (FinanceError, ValidationError):
            result["estimation_complete"] = False
            logger.warning(
                "Earnings estimate unavailable for evidence %s",
                record.pk,
            )

    result["estimated_earnings"] = str(total)
    result["estimated_transactions"] = rows

    return result
