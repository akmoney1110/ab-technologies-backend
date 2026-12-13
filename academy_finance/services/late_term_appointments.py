"""Resolve previously vacant academic tuition entitlements.

Original signed payment snapshots are never modified.
"""

from django.db import transaction
from django.utils import timezone

from learning.models import AcademicTermAppointment

from academy_finance.services.ledger import FinanceError
from academy_finance.services.term_payment_snapshots import (
    validate_term_snapshot,
)
from academy_finance.commission_config import (
    COMMISSION_EFFECTIVE_AT,
)


def resolve_vacant_appointment(*, snapshot, term_number):
    if snapshot.environment != "LIVE":
        return None

    if snapshot.learning_mode != "LIVE_TEACHER":
        return None

    if snapshot.verified_at < COMMISSION_EFFECTIVE_AT:
        return None

    if term_number not in (1, 2, 3):
        raise FinanceError("Invalid academic term.")

    # Never replace an original payment-time appointment.
    if any(
        item["term_number"] == term_number
        for item in snapshot.appointments
    ):
        return None

    # Use the first subsequent official appointment.
    # Do not silently transfer entitlement to a replacement.
    appointment = (
        AcademicTermAppointment.objects
        .filter(
            level_id=snapshot.level_id,
            term_number=term_number,
            assigned_at__gt=snapshot.verified_at,
            assigned_at__lte=timezone.now(),
        )
        .order_by("assigned_at", "pk")
        .first()
    )

    if appointment is None:
        return None

    if not (
        appointment.is_active
        and appointment.ended_at is None
        and appointment.teacher.is_active
        and appointment.teacher.role == "TEACHER"
    ):
        return None

    return appointment


def estimated_appointments(*, snapshot):
    validate_term_snapshot(snapshot)

    appointments = [
        dict(item)
        for item in snapshot.appointments
    ]

    assigned_terms = {
        item["term_number"]
        for item in appointments
    }

    for term_number in (1, 2, 3):
        if term_number in assigned_terms:
            continue

        appointment = resolve_vacant_appointment(
            snapshot=snapshot,
            term_number=term_number,
        )

        if appointment is not None:
            appointments.append({
                "term_number": term_number,
                "teacher_id": appointment.teacher_id,
                "appointment_id": appointment.pk,
            })

    return sorted(
        appointments,
        key=lambda item: item["term_number"],
    )


@transaction.atomic
def attribute_new_pending_term(*, row):
    from .live_pending import pending_enabled
    from .term_wallets import credit_term
    from academy_finance.models import AcademicTermEntitlement

    if not pending_enabled():
        raise FinanceError("LIVE pending accounting disabled.")

    row = (
        AcademicTermEntitlement.objects
        .select_for_update()
        .get(pk=row.pk)
    )

    if row.status != "AWAITING_APPOINTMENT":
        return row

    if row.teacher_id or row.appointment_id:
        raise FinanceError("Conflicting vacant entitlement.")

    allocation = row.allocation
    snapshot = row.snapshot

    validate_term_snapshot(snapshot)

    if not (
        row.environment == "LIVE"
        and allocation.environment == "LIVE"
        and row.currency == allocation.currency and row.currency in ("NGN", "USD")
        and snapshot.currency == row.currency
        and snapshot.level_id == row.level_id
        and snapshot.payment_id == allocation.academic_payment_id
        and snapshot.student_id == allocation.student_id
        and allocation.policy_snapshot.get("teacher_split")
            == "ACADEMIC_TERM_10_PERCENT_V1"
    ):
        raise FinanceError("Invalid vacant entitlement identity.")

    appointment = resolve_vacant_appointment(
        snapshot=snapshot,
        term_number=row.term_number,
    )

    if appointment is None:
        return row

    appointment = (
        AcademicTermAppointment.objects
        .select_for_update()
        .get(pk=appointment.pk)
    )

    if not (
        appointment.is_active
        and appointment.ended_at is None
        and appointment.teacher.is_active
        and appointment.teacher.role == "TEACHER"
    ):
        return row

    row.teacher_id = appointment.teacher_id
    row.appointment_id = appointment.pk
    row.status = "PENDING_FULFILLMENT"

    row.save(update_fields=[
        "teacher",
        "appointment",
        "status",
    ])

    credit_term(row)

    return row
