from decimal import Decimal

from django.db.models import Sum

from academy_finance.models import (
    FinanceWallet,
    CommissionEarning,
    AcademicTermEntitlement,
    WithdrawalRequest,
    PaymentFinancialEvidence,
    RevenueAllocation,
    ReferralPartner,
    ReferralAttribution,
    LedgerEntry,
)

from academy_finance.services.ledger import (
    wallet_summary,
    FinanceError,
)

from academy_finance.services.referrals import (
    require_active_user,
    require_director,
)

ZERO = Decimal("0.00")


def total(queryset, field):

    return queryset.aggregate(
        value=Sum(field)
    )["value"] or ZERO


def wallet_details(wallet):

    data = wallet_summary(wallet)
    data["id"] = wallet.pk

    # FTA_WALLET_ESTIMATES_V1
    from academy_finance.services.estimated_earnings import wallet_estimates
    data.update(wallet_estimates(wallet))


    data["earnings"] = list(
        CommissionEarning.objects.filter(
            wallet=wallet
        ).order_by("-created_at").values(
            "reference",
            "amount",
            "status",
            "description",
            "created_at",
            "released_at",
        )[:20]
    )

    # FTA_TEACHER_TERM_EARNINGS_HISTORY_V1
    if wallet.kind == "TEACHER":
        terms = AcademicTermEntitlement.objects.filter(
            teacher_id=wallet.owner_id,
            currency=wallet.currency,
            environment=wallet.environment,
        ).select_related(
            "allocation__academic_payment",
            "level",
        ).order_by("-pk")[:20]

        for term in terms:
            data["earnings"].append({
                "reference": f"academic-term-{term.pk}",
                "amount": str(term.amount),
                "status": term.status,
                "description": (
                    f"{term.level} - Term {term.term_number} "
                    "teaching entitlement"
                ),
                "created_at": (
                    term.allocation.academic_payment.verified_at
                ),
                "released_at": term.released_at,
                "source": "ACADEMIC_TERM",
                "term_number": term.term_number,
                "appointment_id": term.appointment_id,
            })

        data["earnings"].sort(
            key=lambda item: (
                item["created_at"].isoformat()
                if item.get("created_at") else ""
            ),
            reverse=True,
        )

        data["earnings"] = data["earnings"][:20]

    # FTA_TEACHER_AUTOMATIC_RELEASE_V1
    if wallet.kind == "TEACHER":
        from datetime import timedelta
        from django.utils import timezone
        from .financial_control import restriction, earning_state

        r = restriction(wallet)

        for item in data["earnings"]:
            reference = str(item["reference"])

            if item.get("source") == "ACADEMIC_TERM":
                key = "term:" + reference.removeprefix("academic-term-")
            else:
                key = "earning:" + reference

            credit = LedgerEntry.objects.filter(
                wallet=wallet,
                event_key=key + ":credit:0",
                bucket="PENDING",
            ).first()

            held, reversed_amount = earning_state(wallet, key)

            item["release_due_at"] = (
                credit.created_at + timedelta(days=14)
                if credit else None
            )

            item["payment_held"] = bool(
                held or reversed_amount or
                (r and (r.hold_pending or r.block_withdrawals))
            )

            item["release_policy"] = "AUTOMATIC_14_DAYS"

            if item["status"] in (
                "PENDING", "PENDING_FULFILLMENT", "FULFILLED"
            ):
                if item["payment_held"]:
                    item["display_status"] = "ON_HOLD"
                elif not item["release_due_at"]:
                    item["display_status"] = "AWAITING_CREDIT"
                elif item["release_due_at"] <= timezone.now():
                    item["display_status"] = "AWAITING_RELEASE"
                else:
                    item["display_status"] = "HOLDING_PERIOD"
            else:
                item["display_status"] = item["status"]

    data["withdrawals"] = list(
        WithdrawalRequest.objects.filter(
            wallet=wallet
        ).order_by("-created_at").values(
            "reference",
            "amount",
            "transfer_fee",
            "status",
            "created_at",
            "completed_at",
        )[:20]
    )

    return data



def referral_ngn_visible(wallet):
    """Preserve historical NGN wallet visibility."""
    return bool(
        wallet
        and wallet.kind == "REFERRAL"
        and wallet.currency == "NGN"
        and wallet.environment == "LIVE"
        and (
            CommissionEarning.objects.filter(
                wallet=wallet, amount__gt=0
            ).exists()
            or LedgerEntry.objects.filter(
                wallet=wallet, amount__gt=0
            ).exists()
            or WithdrawalRequest.objects.filter(
                wallet=wallet
            ).exists()
        )
    )


def referral_dashboard(*, user):

    require_active_user(user)

    partner = ReferralPartner.objects.filter(
        user=user
    ).first()

    if partner is None:

        return {
            "registered": False,
            "wallets": [],
        }

    referrals = ReferralAttribution.objects.filter(
        partner=partner
    )

    wallets = FinanceWallet.objects.filter(
        owner=user,
        kind="REFERRAL",
        environment="LIVE",
    ).order_by("currency")

    # Historical credits, not current balance, determine NGN visibility.
    # Immutable LIVE ledger history also protects visibility after reversals.
    ngn = wallets.filter(currency="NGN").first()
    ngn_unlocked = referral_ngn_visible(ngn)
    visible = [w for w in wallets if w.currency == "USD" or ngn_unlocked]
    visible.sort(key=lambda w: w.currency != "USD")
    return {
        "visible_currencies": ["USD", "NGN"] if ngn_unlocked else ["USD"],
        "registered": True,
        "status": partner.status,
        "referral_code": (
            partner.code
            if partner.status == "ACTIVE"
            else None
        ),
        "referral_link": (
            "https://firsttechacademy.abtechbridge.com"
            "/academy/register?ref=" + partner.code
            if partner.status == "ACTIVE"
            else None
        ),
        "total_referrals": referrals.count(),
        "eligible_referrals": referrals.filter(
            is_eligible=True
        ).count(),
        "wallets": [
            wallet_details(wallet)
            for wallet in visible
        ],
    }


def teacher_dashboard(*, user):

    require_active_user(user)

    if user.role != "TEACHER":

        raise FinanceError(
            "Teacher account required."
        )

    # FTA_TEACHER_AUTO_WALLET_V1
    from academy_finance.services.ledger import get_wallet

    for currency in ("NGN", "USD"):
        get_wallet(
            owner=user,
            kind="TEACHER",
            currency=currency,
            environment="LIVE",
        )

    wallets = FinanceWallet.objects.filter(
        owner=user,
        kind="TEACHER",
        environment="LIVE",
    ).order_by("currency")

    return {
        "teacher_id": user.pk,
        "academic_terms": {currency: __import__("academy_finance.services.term_entitlements", fromlist=["teacher_term_summary"]).teacher_term_summary(teacher=user, currency=currency, environment="LIVE") for currency in ("NGN", "USD")},
        "wallets": [
            wallet_details(wallet)
            for wallet in wallets
        ],
    }


def academy_dashboard(*, user):

    require_director(user)

    currencies = []

    for currency in ("NGN", "USD"):

        evidence = PaymentFinancialEvidence.objects.filter(
            currency=currency,
            environment="LIVE",
        )

        reconciled = evidence.filter(
            status="RECONCILED"
        )

        allocations = RevenueAllocation.objects.filter(
            currency=currency,
            environment="LIVE",
        )

        earnings = CommissionEarning.objects.filter(
            wallet__currency=currency,
            wallet__environment="LIVE",
        )

        wallets = FinanceWallet.objects.filter(
            currency=currency,
            environment="LIVE",
        )

        currencies.append({
            "currency": currency,
            "unassigned_term_entitlements": str(__import__("academy_finance.services.term_entitlements", fromlist=["unassigned_term_reserve"]).unassigned_term_reserve(currency=currency, environment="LIVE")),

            "gross_revenue": total(
                evidence,
                "gross_amount",
            ),

            "reconciled_revenue": total(
                reconciled,
                "distributable_amount",
            ),

            "effective_deductions": total(
                reconciled,
                "processing_fee",
            ),

            "unreconciled_gross": total(
                evidence.exclude(
                    status="RECONCILED"
                ),
                "gross_amount",
            ),

            "allocated_revenue": total(
                allocations,
                "distributable_amount",
            ),

            "academy_allocations": total(
                allocations,
                "academy_amount",
            ),

            "teacher_allocations": total(
                allocations,
                "teacher_amount",
            ),

            "referral_allocations": total(
                allocations,
                "referral_amount",
            ),

            "teacher_pending": total(
                LedgerEntry.objects.filter(
                    wallet__environment="LIVE",
                    wallet__currency=currency,
                    wallet__kind="TEACHER",
                    bucket="PENDING",
                ),
                "amount",
            ),

            "referral_pending": total(
                earnings.filter(
                    wallet__kind="REFERRAL",
                    status="PENDING",
                ),
                "amount",
            ),

            "academy_wallets": [
                wallet_details(wallet)
                for wallet in wallets.filter(
                    kind="ACADEMY"
                )
            ],

            "teacher_wallets": [
                wallet_summary(wallet)
                for wallet in wallets.filter(
                    kind="TEACHER"
                )
            ],

            "referral_wallets": [
                wallet_summary(wallet)
                for wallet in wallets.filter(
                    kind="REFERRAL"
                )
            ],

            "reconciled_payments": reconciled.count(),

            "unreconciled_payments": evidence.exclude(
                status="RECONCILED"
            ).count(),
        })

    return {
        "institution": "First Tech Academy",
        "currencies": currencies,
        "funds_availability_verified": False,
    }
