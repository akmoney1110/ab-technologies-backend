"""
First Tech Academy — Academic Term Commission Policy.

Academic Live Teacher tuition:
    Term 1: 10%
    Term 2: 10%
    Term 3: 10%

Unassigned term entitlements remain unallocated.

Calculation only. Does not post financial transactions,
release earnings or authorize withdrawals.
"""

from decimal import Decimal

from django.apps import apps

from academy_finance.services.ledger import (
    FinanceError,
    money,
)

from academy_finance.services.commissions import (
    calculate_allocation,
    commission_amount,
)


ZERO = Decimal("0.00")
TERM_RATE = Decimal("10.00")
TOTAL_TEACHER_RATE = Decimal("30.00")

OFFICIAL_FORM_IDS = (
    1, 3, 14,
    5, 6, 7,
    8, 9, 10,
    11, 12, 13,
)

POLICY_VERSION = "ACADEMIC_TERM_10_PERCENT_V1"


def resolve_term_appointments(*, enrollment):

    if enrollment.level_id not in OFFICIAL_FORM_IDS:
        raise FinanceError(
            "Enrollment requires official Form mapping."
        )

    if enrollment.learning_mode == "SELF_PACED":
        return []

    if enrollment.learning_mode != "LIVE_TEACHER":
        raise FinanceError(
            "Unsupported academic learning mode."
        )

    Appointment = apps.get_model(
        "learning",
        "AcademicTermAppointment",
    )

    appointments = list(
        Appointment.objects.filter(
            level_id=enrollment.level_id,
            is_active=True,
            teacher__is_active=True,
            teacher__role="TEACHER",
        ).order_by("term_number").values(
            "pk",
            "term_number",
            "teacher_id",
        )
    )

    return [
        {
            "appointment_id": item["pk"],
            "term_number": item["term_number"],
            "teacher_id": item["teacher_id"],
        }
        for item in appointments
    ]


def calculate_academic_term_allocation(
    *,
    gross_amount,
    processing_fee,
    referral_percentage,
    teacher_percentage,
    learning_mode,
    referral_eligible,
    term_appointments,
):

    teacher_rate = money(teacher_percentage)

    if learning_mode == "SELF_PACED":

        if teacher_rate != ZERO:
            raise FinanceError(
                "Self-paced teacher commission must be zero."
            )

        result = calculate_allocation(
            gross_amount=gross_amount,
            processing_fee=processing_fee,
            referral_percentage=referral_percentage,
            teacher_percentage=ZERO,
            learning_mode=learning_mode,
            referral_eligible=referral_eligible,
            teacher_ids=[],
        )

        result.update({
            "commission_policy": POLICY_VERSION,
            "term_allocations": [],
            "unassigned_teacher_amount": ZERO,
            "assigned_teacher_amount": ZERO,
            "allocation_authorized": False,
        })

        return result

    if learning_mode != "LIVE_TEACHER":
        raise FinanceError(
            "Unsupported academic learning mode."
        )

    if teacher_rate != TOTAL_TEACHER_RATE:
        raise FinanceError(
            "Academic Live Teacher commission must be 30%."
        )

    appointments = {}

    for item in term_appointments:

        term = item["term_number"]
        teacher_id = item["teacher_id"]
        appointment_id = item["appointment_id"]

        if type(term) is not int or term not in (1, 2, 3):
            raise FinanceError("Invalid appointment term.")

        if type(teacher_id) is not int or teacher_id <= 0:
            raise FinanceError("Invalid appointed teacher.")

        if (
            type(appointment_id) is not int
            or appointment_id <= 0
        ):
            raise FinanceError("Invalid appointment identifier.")

        if term in appointments:
            raise FinanceError(
                f"Multiple teachers appointed to Term {term}."
            )

        appointments[term] = item

    # Reuse the existing validated calculation for
    # net tuition and referral commission.
    # Teacher distribution is handled separately below.

    result = calculate_allocation(
        gross_amount=gross_amount,
        processing_fee=processing_fee,
        referral_percentage=referral_percentage,
        teacher_percentage=ZERO,
        learning_mode=learning_mode,
        referral_eligible=referral_eligible,
        teacher_ids=[],
    )

    net = result["distributable_amount"]

    teacher_pool = commission_amount(
        net,
        TOTAL_TEACHER_RATE,
    )

    academy_amount = (
        net
        - result["referral_amount"]
        - teacher_pool
    )

    if academy_amount < ZERO:
        raise FinanceError(
            "Commission percentages exceed available revenue."
        )

    # Divide the 30% pool into three equal term shares.
    # Preserve every minor currency unit.

    total_cents = int(teacher_pool * 100)

    share, remainder = divmod(total_cents, 3)

    term_allocations = []
    teacher_totals = {}
    unassigned = ZERO

    for term in (1, 2, 3):

        cents = share + (
            1 if term <= remainder else 0
        )

        amount = (
            Decimal(cents) / 100
        ).quantize(Decimal("0.01"))

        appointment = appointments.get(term)

        if appointment:

            teacher_id = appointment["teacher_id"]

            teacher_totals[teacher_id] = (
                teacher_totals.get(teacher_id, ZERO)
                + amount
            )

            term_allocations.append({
                "term_number": term,
                "percentage": TERM_RATE,
                "teacher_id": teacher_id,
                "appointment_id": appointment["appointment_id"],
                "amount": amount,
                "status": "PENDING_FULFILLMENT",
            })

        else:

            unassigned += amount

            term_allocations.append({
                "term_number": term,
                "percentage": TERM_RATE,
                "teacher_id": None,
                "appointment_id": None,
                "amount": amount,
                "status": "AWAITING_APPOINTMENT",
            })

    assigned = sum(
        teacher_totals.values(),
        ZERO,
    )

    if assigned + unassigned != teacher_pool:
        raise FinanceError(
            "Teacher commission conservation failed."
        )

    if (
        result["processing_fee"]
        + result["referral_amount"]
        + assigned
        + unassigned
        + academy_amount
        != result["gross_amount"]
    ):
        raise FinanceError(
            "Academic revenue conservation failed."
        )

    result.update({
        "commission_policy": POLICY_VERSION,
        "teacher_amount": teacher_pool,
        "academy_amount": academy_amount,
        "assigned_teacher_amount": assigned,
        "unassigned_teacher_amount": unassigned,
        "term_allocations": term_allocations,
        "teacher_allocations": [
            {
                "teacher_id": teacher_id,
                "amount": amount,
            }
            for teacher_id, amount
            in sorted(teacher_totals.items())
            if amount > ZERO
        ],
        "allocation_authorized": False,
    })

    return result
