from django.conf import settings
from django.db import transaction
from django.utils import timezone
from django.utils.module_loading import import_string

from academy_finance.models import (
    CommissionEarning,
    AcademicTermEntitlement,
    PaymentFinancialEvidence,
    LedgerEntry,
    FinanceWallet,
)

from .ledger import FinanceError, release_pending
from .teacher_maturity import (
    require_teacher_maturity,
    require_teacher_payment_permission,
    teacher_release_date,
)
from .live_pending import pending_enabled
from .referrals import require_director
from .reconciliation import validate_reconciliation_record


def require(condition, message):
    if not condition:
        raise FinanceError(message)


def validate_allocation(allocation):
    require(
        pending_enabled(),
        "LIVE accounting environment required."
    )

    require(
        allocation.environment == "LIVE"
        and (allocation.currency == "NGN" or (allocation.currency == "USD" and allocation.provider == "FLUTTERWAVE")),
        "LIVE NGN allocation required."
    )

    snapshot = allocation.policy_snapshot

    record = PaymentFinancialEvidence.objects.select_for_update().get(
        pk=snapshot["financial_evidence_id"]
    )

    require(
        record.status == "RECONCILED"
        and record.environment == "LIVE"
        and record.currency == allocation.currency
        and record.provider == allocation.provider
        and record.provider_reference == allocation.provider_reference
        and record.academic_payment_id == allocation.academic_payment_id
        and record.professional_payment_id == allocation.professional_payment_id
        and record.evidence_digest == snapshot["financial_evidence_digest"]
        and record.distributable_amount == allocation.distributable_amount,
        "Financial reconciliation mismatch."
    )

    validate_reconciliation_record(record)

    guard = getattr(
        settings,
        "ACADEMY_EARNING_RELEASE_GUARD",
        None
    )

    require(
        isinstance(guard, str) and bool(guard),
        "Refund and dispute clearance service required."
    )

    require(
        import_string(guard)(allocation) is True,
        "Payment has not received release clearance."
    )


def validate_credit(wallet, amount, event_key, allocation):
    require(
        wallet.is_active
        and wallet.environment == "LIVE"
        and wallet.currency == allocation.currency,
        "Invalid LIVE wallet."
    )

    require(
        LedgerEntry.objects.filter(
            wallet=wallet,
            event_key=f"{event_key}:0",
            bucket="PENDING",
            amount=amount,
            source_reference=str(allocation.reference)
        ).exists(),
        "Original pending credit missing."
    )


@transaction.atomic
def release_live_earning(*, earning_id, director, early_release=False):
    require_director(director)

    earning = CommissionEarning.objects.select_for_update().get(
        pk=earning_id
    )

    wallet = FinanceWallet.objects.select_for_update().get(
        pk=earning.wallet_id
    )

    require(
        wallet.kind in ("REFERRAL", "ACADEMY", "TEACHER"),
        "Unsupported earning wallet."
    )

    require(
        wallet.environment == "LIVE",
        "LIVE wallet required."
    )

    if earning.status == "AVAILABLE":
        return earning

    require(
        earning.status == "PENDING",
        "Pending earning required."
    )

    validate_allocation(earning.allocation)

    if wallet.kind == "TEACHER":
        require(
            earning.allocation.professional_payment_id
            and wallet.owner.is_active
            and wallet.owner.role == "TEACHER"
            and wallet.owner_id in earning.allocation.policy_snapshot["teacher_ids"],
            "Valid professional teacher entitlement required."
        )

        maturity_args = dict(
            wallet=wallet,
            amount=earning.amount,
            event_key=f"earning:{earning.reference}:credit",
            allocation=earning.allocation,
        )
        if early_release:
            require_teacher_payment_permission(
                wallet=wallet,
                event_key=f"earning:{earning.reference}:credit",
            )
            teacher_release_date(**maturity_args)
        else:
            require_teacher_maturity(**maturity_args)

    if wallet.kind == "REFERRAL":
        require(
            earning.release_after is not None
            and (early_release or earning.release_after <= timezone.now()),
            "Referral holding period has not expired."
        )

        require(
            wallet.owner.is_active
            and wallet.owner.academy_referral_partner.status == "ACTIVE",
            "Active referral partner required."
        )

    validate_credit(
        wallet,
        earning.amount,
        f"earning:{earning.reference}:credit",
        earning.allocation
    )

    release_pending(
        wallet_id=wallet.pk,
        amount=earning.amount,
        event_key=f"earning:{earning.reference}:release",
        source_reference=str(earning.allocation.reference),
        description=(
            "Director-authorized early earning release"
            if early_release else
            "Approved LIVE earning release"
        )
    )

    earning.status = "AVAILABLE"
    earning.released_at = timezone.now()
    earning.released_by = director

    earning.save(update_fields=[
        "status", "released_at", "released_by"
    ])

    return earning


@transaction.atomic
def approve_live_term(*, entitlement_id, director, evidence):
    require_director(director)

    row = AcademicTermEntitlement.objects.select_for_update().get(
        pk=entitlement_id
    )

    require(
        row.environment == "LIVE"
        and row.status == "PENDING_FULFILLMENT",
        "Pending LIVE term required."
    )

    require(
        row.teacher_id and row.appointment_id
        and row.appointment.teacher_id == row.teacher_id
        and row.appointment.level_id == row.level_id
        and row.appointment.term_number == row.term_number,
        "Invalid teacher appointment."
    )

    require(
        isinstance(evidence, str)
        and 20 <= len(evidence.strip()) <= 4000,
        "Documented fulfillment evidence required."
    )

    validate_allocation(row.allocation)

    row.fulfillment_evidence = {
        "director_attestation": evidence.strip(),
        "director_id": director.pk
    }

    row.fulfilled_by = director
    row.fulfilled_at = timezone.now()
    row.status = "FULFILLED"

    row.save(update_fields=[
        "fulfillment_evidence",
        "fulfilled_by",
        "fulfilled_at",
        "status"
    ])

    return row


@transaction.atomic
def release_live_term(*, entitlement_id, director, early_release=False):
    require_director(director)

    row = AcademicTermEntitlement.objects.select_for_update().get(
        pk=entitlement_id
    )

    require(
        row.environment == "LIVE",
        "LIVE term required."
    )

    if row.status == "AVAILABLE":
        return row

    require(
        row.status in ("PENDING_FULFILLMENT", "FULFILLED")
        and row.teacher_id
        and row.appointment_id
        and row.appointment.teacher_id == row.teacher_id
        and row.appointment.level_id == row.level_id
        and row.appointment.term_number == row.term_number
        and row.teacher.is_active
        and row.teacher.role == "TEACHER",
        "Valid funded teacher entitlement required."
    )

    validate_allocation(row.allocation)

    if row.amount > 0:
        wallet = FinanceWallet.objects.select_for_update().get(
            owner_id=row.teacher_id,
            kind="TEACHER",
            currency=row.currency,
            environment="LIVE"
        )

        validate_credit(
            wallet,
            row.amount,
            f"term:{row.pk}:credit",
            row.allocation
        )

        maturity_args = dict(
            wallet=wallet,
            amount=row.amount,
            event_key=f"term:{row.pk}:credit",
            allocation=row.allocation,
        )
        if early_release:
            require_teacher_payment_permission(
                wallet=wallet,
                event_key=f"term:{row.pk}:credit",
            )
            teacher_release_date(**maturity_args)
        else:
            require_teacher_maturity(**maturity_args)

        release_pending(
            wallet_id=wallet.pk,
            amount=row.amount,
            event_key=f"term:{row.pk}:release",
            source_reference=str(row.allocation.reference),
            description=(
                "Director-authorized early teacher release"
                if early_release else
                "Automatic 14-day academic teacher release"
            )
        )

    if row.amount == 0:
        from datetime import timedelta
        require(
            timezone.now() >= row.created_at + timedelta(days=14),
            "Teacher entitlement is within its holding period."
        )

    row.status = "AVAILABLE"
    row.released_at = timezone.now()

    row.save(update_fields=[
        "status", "released_at"
    ])

    return row
