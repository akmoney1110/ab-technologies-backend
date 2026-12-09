from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone

from academy_finance.models import (
    CommissionPolicy,
    RevenueAllocation,
    CommissionEarning,
    ReferralAttribution,
    FinanceWallet,
)

from academy_finance.services.commissions import (
    calculate_allocation,
)

from academy_finance.services.ledger import (
    FinanceError,
    get_wallet,
    credit_pending,
    money,
)

User = get_user_model()
ZERO = Decimal("0.00")


@transaction.atomic
def allocate_test_payment(
    *,
    payment,
    division,
    learning_mode,
    policy_id,
    processing_fee,
    teacher_ids,
):

    if division not in ("ACADEMIC", "PROFESSIONAL"):
        raise FinanceError("Unsupported programme division.")

    expected_model = {
        "ACADEMIC": "AcademyPaymentTransaction",
        "PROFESSIONAL": "ProfessionalPaymentTransaction",
    }[division]

    if (
        payment._meta.app_label != "learning"
        or payment._meta.object_name != expected_model
        or not payment.pk
    ):
        raise FinanceError("Invalid payment model.")

    payment = (
        type(payment).objects
        .select_for_update()
        .get(pk=payment.pk)
    )

    if payment.environment != "TEST":
        raise FinanceError(
            "Only TEST allocations are currently permitted."
        )

    if (
        payment.status != "VERIFIED"
        or payment.invoice.status != "PAID"
        or not payment.verified_at
        or payment.verified_at > timezone.now()
        or not payment.provider_reference
        or payment.amount != payment.invoice.amount
        or payment.currency != payment.invoice.currency
    ):
        raise FinanceError(
            "Valid verified test payment required."
        )

    if payment.provider not in ("PAYSTACK", "FLUTTERWAVE"):
        raise FinanceError("Unsupported payment provider.")

    if payment.currency not in ("NGN", "USD"):
        raise FinanceError("Unsupported currency.")

    payment_field = (
        "academic_payment"
        if division == "ACADEMIC"
        else "professional_payment"
    )

    existing = RevenueAllocation.objects.filter(
        **{payment_field: payment}
    ).first()

    term_based = division == "ACADEMIC" and learning_mode == "LIVE_TEACHER"
    term_snapshot = None
    if term_based:
        from .term_payment_snapshots import capture_term_payment_snapshot
        term_snapshot, _ = capture_term_payment_snapshot(payment=payment)
        if term_snapshot.learning_mode != learning_mode:
            raise FinanceError("Payment learning mode mismatch.")
        teacher_ids = [x["teacher_id"] for x in term_snapshot.appointments]
    teacher_ids = sorted(set(teacher_ids))
    fee = money(processing_fee)

    if existing:
        snapshot = existing.policy_snapshot

        if (
            existing.policy_id != policy_id
            or existing.processing_fee != fee
            or snapshot.get("learning_mode") != learning_mode
            or snapshot.get("teacher_ids") != teacher_ids
        ):
            raise FinanceError(
                "Conflicting allocation replay."
            )

        return existing, False

    policy = (
        CommissionPolicy.objects
        .select_for_update()
        .get(pk=policy_id)
    )

    if (
        policy.division != division
        or policy.learning_mode != learning_mode
    ):
        raise FinanceError(
            "Commission policy does not match programme."
        )

    student = payment.invoice.application.applicant

    if student.role != "STUDENT":
        raise FinanceError("Invalid student account.")

    attribution = (
        ReferralAttribution.objects
        .select_related("partner__user")
        .filter(
            student=student,
            is_eligible=True,
            partner__status="ACTIVE",
            partner__user__is_active=True,
            partner__user__is_email_verified=True,
            attributed_at__lte=payment.verified_at,
        )
        .exclude(partner__user=student)
        .first()
    )

    teachers = {
        user.pk: user
        for user in User.objects.filter(
            pk__in=teacher_ids,
            role="TEACHER",
            is_active=True,
        )
    }

    if set(teachers) != set(teacher_ids):
        raise FinanceError(
            "One or more teachers are ineligible."
        )

    if term_based:
        from .academic_term_commissions import calculate_academic_term_allocation
        result = calculate_academic_term_allocation(
            gross_amount=payment.amount, processing_fee=fee,
            referral_percentage=policy.referral_percentage,
            teacher_percentage=policy.teacher_percentage,
            learning_mode=learning_mode, referral_eligible=attribution is not None,
            term_appointments=term_snapshot.appointments,
        )
    else:
        result = calculate_allocation(
            gross_amount=payment.amount,
            processing_fee=fee,
            referral_percentage=policy.referral_percentage,
            teacher_percentage=policy.teacher_percentage,
            learning_mode=learning_mode,
            referral_eligible=attribution is not None,
            teacher_ids=teacher_ids,
        )

    snapshot = {
        "schema": 1,
        "environment": "TEST",
        "division": division,
        "learning_mode": learning_mode,
        "policy_id": policy.pk,
        "policy_version": policy.version,
        "commission_basis": "NET_AFTER_FEES",
        "referral_percentage": str(
            policy.referral_percentage
        ),
        "teacher_percentage": str(
            policy.teacher_percentage
        ),
        "referral_hold_days": policy.referral_hold_days,
        "teacher_requires_approval": True,
        "teacher_ids": teacher_ids,
        "teacher_split": "ACADEMIC_TERM_10_PERCENT_V1" if term_based else "EQUAL",
        "referral_attribution_id": (
            attribution.pk if attribution else None
        ),
        "referral_partner_id": (
            attribution.partner_id if attribution else None
        ),
        "payment_reference": str(payment.reference),
        "invoice_id": payment.invoice_id,
    }

    allocation = RevenueAllocation.objects.create(
        **{payment_field: payment},
        student=student,
        policy=policy,
        currency=payment.currency,
        environment="TEST",
        provider=payment.provider,
        provider_reference=payment.provider_reference,
        gross_amount=result["gross_amount"],
        processing_fee=result["processing_fee"],
        distributable_amount=result["distributable_amount"],
        referral_amount=result["referral_amount"],
        teacher_amount=result["teacher_amount"],
        academy_amount=result["academy_amount"],
        policy_snapshot=snapshot,
    )

    entitlements = []

    if result["referral_amount"] > ZERO:

        wallet = get_wallet(
            owner=attribution.partner.user,
            kind="REFERRAL",
            currency=payment.currency,
            environment="TEST",
        )

        entitlements.append({
            "wallet": wallet,
            "amount": result["referral_amount"],
            "description": "Referral tuition commission",
            "release_after": (
                payment.verified_at
                + timedelta(days=policy.referral_hold_days)
            ),
        })

    for item in ([] if term_based else result["teacher_allocations"]):

        wallet = get_wallet(
            owner=teachers[item["teacher_id"]],
            kind="TEACHER",
            currency=payment.currency,
            environment="TEST",
        )

        entitlements.append({
            "wallet": wallet,
            "amount": item["amount"],
            "description": "Teacher tuition entitlement",
            "release_after": None,
        })

    if result["academy_amount"] > ZERO:

        wallet = get_wallet(
            owner=None,
            kind="ACADEMY",
            currency=payment.currency,
            environment="TEST",
        )

        entitlements.append({
            "wallet": wallet,
            "amount": result["academy_amount"],
            "description": "Academy tuition revenue",
            "release_after": None,
        })

    total = sum(
        (item["amount"] for item in entitlements),
        ZERO
    )

    if term_based:
        total += allocation.teacher_amount
    if total != allocation.distributable_amount:
        raise FinanceError(
            "Financial entitlement reconciliation failed."
        )

    # Consistent wallet locking order.
    entitlements.sort(
        key=lambda item: item["wallet"].pk
    )

    for item in entitlements:

        wallet = item["wallet"]

        earning = CommissionEarning.objects.create(
            allocation=allocation,
            wallet=wallet,
            amount=item["amount"],
            status="PENDING",
            description=item["description"],
            release_after=item["release_after"],
            entitlement_snapshot={
                "wallet_kind": wallet.kind,
                "owner_id": wallet.owner_id,
                "currency": wallet.currency,
                "environment": wallet.environment,
                "policy_version": policy.version,
            },
        )

        credit_pending(
            wallet_id=wallet.pk,
            amount=earning.amount,
            event_key=f"earning:{earning.reference}:credit",
            source_reference=str(allocation.reference),
            description=earning.description,
            metadata={
                "earning_reference": str(earning.reference),
                "allocation_reference": str(
                    allocation.reference
                ),
            },
        )

    if term_based:
        from .term_entitlements import establish_term_entitlements
        from .term_wallets import credit_term
        rows, _ = establish_term_entitlements(allocation_id=allocation.pk)
        for row in sorted(rows, key=lambda r: (r.teacher_id or 0, r.pk)):
            credit_term(row)
    return allocation, True
