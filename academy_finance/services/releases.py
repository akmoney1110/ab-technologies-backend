from django.db import transaction
from django.utils import timezone

from academy_finance.models import CommissionEarning

from academy_finance.services.ledger import (
    FinanceError,
    release_pending,
)

from academy_finance.services.referrals import (
    require_director,
)


@transaction.atomic
def release_test_earning(*, earning_id, director):

    require_director(director)

    earning = (
        CommissionEarning.objects
        .select_for_update()
        .get(pk=earning_id)
    )

    wallet = earning.wallet
    allocation = earning.allocation

    if (
        wallet.environment != "TEST"
        or allocation.environment != "TEST"
    ):
        raise FinanceError(
            "Live earning releases are disabled."
        )

    if earning.status == "AVAILABLE":
        return earning, False

    if earning.status != "PENDING":
        raise FinanceError(
            "Earning is not eligible for release."
        )

    if not wallet.is_active:
        raise FinanceError("Wallet is inactive.")

    if wallet.currency != allocation.currency:
        raise FinanceError("Currency mismatch.")

    if (
        earning.release_after
        and earning.release_after > timezone.now()
    ):
        raise FinanceError(
            "Commission holding period has not expired."
        )

    if wallet.kind == "REFERRAL":

        from academy_finance.models import ReferralPartner

        if not ReferralPartner.objects.filter(
            user_id=wallet.owner_id,
            status="ACTIVE",
            user__is_active=True,
        ).exists():
            raise FinanceError(
                "Referral partnership is not active."
            )

    release_pending(
        wallet_id=wallet.pk,
        amount=earning.amount,
        event_key=f"earning:{earning.reference}:release",
        source_reference=str(allocation.reference),
        description="Approved earning release",
    )

    earning.status = "AVAILABLE"
    earning.released_at = timezone.now()
    earning.released_by = director

    earning.save(update_fields=[
        "status",
        "released_at",
        "released_by",
    ])

    return earning, True
