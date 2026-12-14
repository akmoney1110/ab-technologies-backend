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


def release_live_term(*, entitlement_id, director):
    """Route legacy callers through the official maturity policy."""
    from .live_earning_release import release_live_term as official_release

    return official_release(
        entitlement_id=entitlement_id,
        director=director,
    )
