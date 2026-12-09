from decimal import Decimal, ROUND_DOWN

from academy_finance.services.ledger import (
    FinanceError,
    money,
    positive_money,
)

ZERO = Decimal("0.00")
CENT = Decimal("0.01")
HUNDRED = Decimal("100.00")


def percentage(value):

    value = money(value)

    if value < ZERO or value > HUNDRED:
        raise FinanceError(
            "Commission percentage must be between 0 and 100."
        )

    return value


def commission_amount(amount, rate):

    return (
        amount * rate / HUNDRED
    ).quantize(
        CENT,
        rounding=ROUND_DOWN
    )


def split_teacher_pool(amount, teacher_ids):

    amount = money(amount)

    if amount < ZERO:
        raise FinanceError("Invalid teacher pool.")

    if any(
        type(pk) is not int or pk <= 0
        for pk in teacher_ids
    ):
        raise FinanceError("Invalid teacher identifier.")

    ids = sorted(set(teacher_ids))

    if not ids:

        if amount != ZERO:
            raise FinanceError(
                "Teacher pool requires eligible teachers."
            )

        return []

    total_cents = int(amount * 100)

    share, remainder = divmod(
        total_cents,
        len(ids)
    )

    allocations = []

    for index, teacher_id in enumerate(ids):

        cents = share + (
            1 if index < remainder else 0
        )

        if cents:

            allocations.append({
                "teacher_id": teacher_id,
                "amount": (
                    Decimal(cents) / 100
                ).quantize(CENT),
            })

    return allocations


def calculate_allocation(
    *,
    gross_amount,
    processing_fee,
    referral_percentage,
    teacher_percentage,
    learning_mode,
    referral_eligible,
    teacher_ids,
):

    gross = positive_money(gross_amount)
    fee = money(processing_fee)

    if fee < ZERO or fee > gross:
        raise FinanceError(
            "Invalid payment processing fee."
        )

    if learning_mode not in (
        "SELF_PACED",
        "LIVE_TEACHER",
    ):
        raise FinanceError(
            "Unsupported commission learning mode."
        )

    if type(referral_eligible) is not bool:
        raise FinanceError(
            "Invalid referral eligibility."
        )

    referral_rate = percentage(
        referral_percentage
    )

    teacher_rate = percentage(
        teacher_percentage
    )

    if referral_rate + teacher_rate > HUNDRED:
        raise FinanceError(
            "Commission percentages exceed 100%."
        )

    if (
        learning_mode == "SELF_PACED"
        and teacher_rate != ZERO
    ):
        raise FinanceError(
            "Self-paced teacher commission must be zero."
        )

    distributable = gross - fee

    referral_amount = (
        commission_amount(
            distributable,
            referral_rate
        )
        if referral_eligible
        else ZERO
    )

    teacher_amount = (
        commission_amount(
            distributable,
            teacher_rate
        )
        if learning_mode == "LIVE_TEACHER"
        else ZERO
    )

    teacher_ids = list(teacher_ids)

    if teacher_amount > ZERO and not teacher_ids:
        raise FinanceError(
            "Teaching allocation requires eligible teachers."
        )

    teacher_allocations = split_teacher_pool(
        teacher_amount,
        teacher_ids
    )

    academy_amount = (
        distributable
        - referral_amount
        - teacher_amount
    )

    if academy_amount < ZERO:
        raise FinanceError(
            "Invalid academy revenue allocation."
        )

    assert sum(
        (
            item["amount"]
            for item in teacher_allocations
        ),
        ZERO
    ) == teacher_amount

    assert (
        fee
        + referral_amount
        + teacher_amount
        + academy_amount
    ) == gross

    return {
        "gross_amount": gross,
        "processing_fee": fee,
        "distributable_amount": distributable,
        "referral_amount": referral_amount,
        "teacher_amount": teacher_amount,
        "academy_amount": academy_amount,
        "teacher_allocations": teacher_allocations,
    }
