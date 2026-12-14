"""Compatibility entry point for professional teacher earnings."""

from .live_earning_release import release_live_earning


def approve_and_release(*, earning_id, director, evidence=None):
    from academy_finance.models import CommissionEarning
    from .ledger import FinanceError
    from .referrals import require_director

    require_director(director)

    if not CommissionEarning.objects.filter(
        pk=earning_id,
        wallet__kind="TEACHER",
        allocation__professional_payment__isnull=False,
    ).exists():
        raise FinanceError("Professional teacher earning required.")

    return release_live_earning(
        earning_id=earning_id,
        director=director,
    )
