from django.db import transaction
from django.utils import timezone

from academy_finance.models import (
    AcademicTermEntitlement,
    PaymentFinancialEvidence,
    FinanceWallet,
)

from .ledger import (
    FinanceError,
    release_pending,
)

from .referrals import require_director
from .live_pending import pending_enabled
from .reconciliation import validate_reconciliation_record
from .term_wallets import wallet_for


def require(condition, message):
    if not condition:
        raise FinanceError(message)


def validate_live_term(row):
    require(
        pending_enabled(),
        "Production financial configuration required."
    )

    require(
        row.environment == "LIVE"
        and row.allocation.environment == "LIVE",
        "LIVE entitlement required."
    )

    require(
        row.currency == row.allocation.currency,
        "Currency mismatch."
    )

    record = PaymentFinancialEvidence.objects.filter(
        academic_payment_id=row.allocation.academic_payment_id,
        environment="LIVE",
        status="RECONCILED",
    ).first()

    require(
        record is not None,
        "Verified settlement required."
    )

    validate_reconciliation_record(record)

    require(
        record.pk == row.allocation.policy_snapshot.get(
            "financial_evidence_id"
        ),
        "Settlement identity mismatch."
    )

    require(
        record.distributable_amount
        == row.allocation.distributable_amount,
        "Settlement amount mismatch."
    )

    require(
        row.teacher_id and row.appointment_id,
        "Official teacher appointment required."
    )

    require(
        row.appointment.teacher_id == row.teacher_id
        and row.appointment.level_id == row.level_id
        and row.appointment.term_number == row.term_number,
        "Teacher appointment mismatch."
    )


@transaction.atomic
def approve_live_fulfillment(
    *,
    entitlement_id,
    director,
    evidence,
):
    require_director(director)

    row = AcademicTermEntitlement.objects.select_for_update().get(
        pk=entitlement_id
    )

    validate_live_term(row)

    require(
        row.status == "PENDING_FULFILLMENT",
        "Term is not awaiting fulfillment."
    )

    require(
        isinstance(evidence, str)
        and 20 <= len(evidence.strip()) <= 4000,
        "Detailed teaching fulfillment evidence required."
    )

    row.fulfillment_evidence = {
        "source": "DIRECTOR_ATTESTATION",
        "description": evidence.strip(),
        "director_id": director.pk,
        "teacher_id": row.teacher_id,
        "level_id": row.level_id,
        "term_number": row.term_number,
    }

    row.fulfilled_by = director
    row.fulfilled_at = timezone.now()
    row.status = "FULFILLED"

    row.save(update_fields=[
        "fulfillment_evidence",
        "fulfilled_by",
        "fulfilled_at",
        "status",
    ])

    return row


@transaction.atomic
def release_live_term(
    *,
    entitlement_id,
    director,
):
    require_director(director)

    row = AcademicTermEntitlement.objects.select_for_update().get(
        pk=entitlement_id
    )

    validate_live_term(row)

    if row.status == "AVAILABLE":
        return row

    require(
        row.status == "FULFILLED"
        and row.fulfilled_by_id
        and row.fulfilled_at,
        "Approved teaching fulfillment required."
    )

    require(
        row.teacher.is_active
        and row.teacher.role == "TEACHER",
        "Active teacher required."
    )

    wallet = wallet_for(row)

    wallet = FinanceWallet.objects.select_for_update().get(
        pk=wallet.pk
    )

    require(
        wallet.environment == "LIVE"
        and wallet.currency == row.currency
        and wallet.owner_id == row.teacher_id
        and wallet.is_active,
        "Invalid teacher wallet."
    )

    if row.amount > 0:
        release_pending(
            wallet_id=wallet.pk,
            amount=row.amount,
            event_key=f"term:{row.pk}:release",
            source_reference=str(row.allocation.reference),
            description="Approved academic term release",
        )

    row.status = "AVAILABLE"
    row.released_at = timezone.now()

    row.save(update_fields=[
        "status",
        "released_at",
    ])

    return row
