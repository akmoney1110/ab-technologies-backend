from decimal import Decimal

from django.db import transaction
from django.db.models import Sum

from academy_finance.models import (
    RevenueAllocation,
    AcademicTermEntitlement,
    AcademicPaymentTermSnapshot,
)

from academy_finance.services.ledger import FinanceError

from academy_finance.services.term_payment_snapshots import (
    validate_term_snapshot,
)

from academy_finance.services.academic_term_commissions import (
    calculate_academic_term_allocation,
)


ZERO = Decimal("0.00")


@transaction.atomic
def establish_term_entitlements(*, allocation_id):

    allocation = (
        RevenueAllocation.objects
        .select_for_update()
        .get(pk=allocation_id)
    )

    # Keep permanent LIVE financial posting disabled
    # until the complete settlement and release flow is ready.

    if allocation.environment != "TEST" and not (allocation.environment == "LIVE" and __import__("academy_finance.services.live_pending", fromlist=["pending_enabled"]).pending_enabled()):
        raise FinanceError(
            "Live term entitlement posting is disabled."
        )

    if not allocation.academic_payment_id:
        raise FinanceError(
            "Academic tuition allocation required."
        )

    snapshot = AcademicPaymentTermSnapshot.objects.filter(
        payment_id=allocation.academic_payment_id
    ).first()

    if snapshot is None:
        raise FinanceError(
            "Payment appointment snapshot missing."
        )

    validate_term_snapshot(snapshot)

    if (
        snapshot.student_id != allocation.student_id
        or snapshot.currency != allocation.currency
        or snapshot.environment != allocation.environment
    ):
        raise FinanceError(
            "Financial snapshot identity mismatch."
        )

    if snapshot.learning_mode != "LIVE_TEACHER":
        raise FinanceError(
            "Live Teacher tuition required."
        )

    if (
        allocation.policy_snapshot.get("teacher_split")
        != "ACADEMIC_TERM_10_PERCENT_V1"
    ):
        raise FinanceError(
            "Legacy allocations cannot be converted automatically."
        )

    result = calculate_academic_term_allocation(
        gross_amount=allocation.gross_amount,
        processing_fee=allocation.processing_fee,
        referral_percentage=allocation.policy_snapshot["referral_percentage"],
        teacher_percentage=allocation.policy_snapshot["teacher_percentage"],
        learning_mode=snapshot.learning_mode,
        referral_eligible=bool(
            allocation.policy_snapshot.get(
                "referral_attribution_id"
            )
        ),
        term_appointments=snapshot.appointments,
    )

    if (
        result["teacher_amount"] != allocation.teacher_amount
        or result["academy_amount"] != allocation.academy_amount
        or result["referral_amount"] != allocation.referral_amount
    ):
        raise FinanceError(
            "Term entitlement totals do not match allocation."
        )

    existing = list(
        AcademicTermEntitlement.objects.filter(
            allocation=allocation
        ).order_by("term_number")
    )

    if existing:

        if len(existing) != 3:
            raise FinanceError(
                "Incomplete term entitlement records."
            )

        for row, item in zip(
            existing,
            result["term_allocations"],
        ):

            if (
                row.snapshot_id != snapshot.pk
                or row.term_number != item["term_number"]
                or row.amount != item["amount"]
                or (item["teacher_id"] is not None and (
                    row.teacher_id != item["teacher_id"]
                    or row.appointment_id != item["appointment_id"]
                ))
            ):
                raise FinanceError(
                    "Conflicting term entitlement replay."
                )

        return existing, False

    created = []

    for item in result["term_allocations"]:

        row = AcademicTermEntitlement.objects.create(
            allocation=allocation,
            snapshot=snapshot,
            level_id=snapshot.level_id,
            term_number=item["term_number"],
            teacher_id=item["teacher_id"],
            appointment_id=item["appointment_id"],
            currency=allocation.currency,
            environment=allocation.environment,
            percentage=item["percentage"],
            amount=item["amount"],
            status=item["status"],
        )

        created.append(row)

    if sum(
        (row.amount for row in created),
        ZERO,
    ) != allocation.teacher_amount:
        raise FinanceError(
            "Term entitlement conservation failed."
        )

    return created, True


def unassigned_term_reserve(*, currency, environment):

    if currency not in ("NGN", "USD"):
        raise FinanceError("Unsupported currency.")

    if environment not in ("TEST", "LIVE"):
        raise FinanceError("Unsupported environment.")

    return (
        AcademicTermEntitlement.objects.filter(
            currency=currency,
            environment=environment,
            status="AWAITING_APPOINTMENT",
        ).aggregate(
            total=Sum("amount")
        )["total"] or ZERO
    )


def teacher_term_summary(*, teacher, currency, environment):

    if not teacher.is_active or teacher.role != "TEACHER":
        raise FinanceError("Active teacher required.")

    if currency not in ("NGN", "USD"):
        raise FinanceError("Unsupported currency.")

    if environment not in ("TEST", "LIVE"):
        raise FinanceError("Unsupported environment.")

    rows = AcademicTermEntitlement.objects.filter(
        teacher=teacher,
        currency=currency,
        environment=environment,
    )

    return {
        "pending_fulfillment": str(
            rows.filter(
                status="PENDING_FULFILLMENT"
            ).aggregate(
                total=Sum("amount")
            )["total"] or ZERO
        ),
        "fulfilled": str(
            rows.filter(
                status="FULFILLED"
            ).aggregate(
                total=Sum("amount")
            )["total"] or ZERO
        ),
        "terms": list(
            rows.values(
                "id",
                "level__name",
                "term_number",
                "amount",
                "status",
                "created_at",
            )
        ),
    }
