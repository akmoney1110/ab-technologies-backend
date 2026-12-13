from decimal import Decimal

from django.db import transaction
from django.utils.crypto import constant_time_compare

from academy_finance.models import (
    PaymentFinancialEvidence,
    SettlementConfirmation,
    RevenueAllocation,
    ReferralAttribution,
    CommissionPolicy,
)

from academy_finance.commission_config import (
    COMMISSION_EFFECTIVE_AT,
)

from academy_finance.services.ledger import (
    FinanceError,
    money,
)

from academy_finance.services.commissions import (
    calculate_allocation,
)

from academy_finance.services.financial_evidence import (
    sign_evidence,
)

from academy_finance.services.reconciliation import (
    validate_reconciliation_record,
)

from academy_finance.services.teacher_entitlements import (
    resolve_teacher_context,
)


def require(condition, message):
    if not condition:
        raise FinanceError(message)


@transaction.atomic
def allocate_live_revenue(*, evidence_id, apply=False):
    return _calculate_live_revenue(
        evidence_id=evidence_id,
        apply=apply,
        estimate=False,
    )


def preview_unsettled_revenue(*, evidence_id):
    return _calculate_live_revenue(
        evidence_id=evidence_id,
        apply=False,
        estimate=True,
    )


@transaction.atomic
def _calculate_live_revenue(*, evidence_id, apply=False, estimate=False):
    require(not (estimate and apply), "Estimates cannot be posted.")

    record = PaymentFinancialEvidence.objects.select_for_update().get(
        pk=evidence_id
    )

    if estimate:
        from .financial_evidence import verify_evidence_signature
        from .settlement import validate_settlement_identity

        verify_evidence_signature(record)

        payment = record.academic_payment or record.professional_payment

        validate_settlement_identity(payment=payment)

        require(
            record.environment == "LIVE"
            and record.status in ("REVIEW", "CAPTURED")
            and payment.environment == "LIVE"
            and record.currency == payment.currency
            and record.provider == payment.provider
            and record.provider_reference == payment.provider_reference
            and record.gross_amount == payment.amount
            and record.reported_fee is not None,
            "Unverified estimate evidence.",
        )

        signed = record.evidence

        require(
            signed.get("payment_id") == payment.pk
            and signed.get("payment_reference") == str(payment.reference)
            and signed.get("provider_reference") == record.provider_reference
            and signed.get("checkout_reference") == payment.checkout_reference
            and signed.get("currency") == record.currency
            and signed.get("environment") == "LIVE"
            and signed.get("provider") == record.provider
            and money(signed["gross_amount"]) == record.gross_amount
            and money(signed["fee_data"]["reported_fee"]) == record.reported_fee,
            "Estimate evidence identity mismatch.",
        )

        calculation_fee = record.reported_fee

    else:
        payment, fee_data = validate_reconciliation_record(
            record
        )

        require(
            record.environment == "LIVE"
            and record.status == "RECONCILED",
            "Verified reconciliation required.",
        )


        calculation_fee = record.processing_fee

    if payment.verified_at < COMMISSION_EFFECTIVE_AT:

        return {
            "status": "HISTORICAL_EXCLUDED",
            "payment_id": payment.pk,
        }

    if not estimate:
        confirmation = SettlementConfirmation.objects.filter(
            financial_evidence=record
        ).first()

        require(
            confirmation is not None,
            "Settlement confirmation missing.",
        )

        snapshot = confirmation.evidence

        require(
            constant_time_compare(
                confirmation.evidence_digest,
                sign_evidence(snapshot),
            ),
            "Invalid settlement signature.",
        )

        require(
            snapshot.get("financial_evidence_id") == record.pk
            and snapshot.get("financial_evidence_digest")
            == record.evidence_digest
            and snapshot.get("payment_reference")
            == str(payment.reference)
            and snapshot.get("provider_reference")
            == record.provider_reference
            and snapshot.get("currency") == record.currency
            and snapshot.get("environment") == "LIVE"
            and snapshot.get("provider") == record.provider
            and snapshot.get("source")
            == "AUTHENTICATED_PROVIDER_SETTLEMENT",
            "Settlement identity mismatch.",
        )

        require(
            confirmation.gross_amount == record.gross_amount
            and confirmation.net_amount
            == record.distributable_amount
            and confirmation.effective_deduction
            == record.processing_fee
            and money(snapshot["net_amount"])
            == record.distributable_amount
            and money(snapshot["gross_amount"])
            == record.gross_amount
            and money(snapshot["effective_deduction"])
            == record.processing_fee
            and record.gross_amount
            == record.processing_fee + record.distributable_amount,
            "Settlement amount mismatch.",
        )

    require(
        (record.currency == "NGN" or (record.currency == "USD" and record.provider == "FLUTTERWAVE")),
        "Unsupported live settlement currency.",
    )

    field = (
        "academic_payment"
        if record.academic_payment_id
        else "professional_payment"
    )

    division = (
        "ACADEMIC"
        if field == "academic_payment"
        else "PROFESSIONAL"
    )

    existing = RevenueAllocation.objects.filter(
        **{field: payment}
    ).first()

    if existing:

        require(
            existing.environment == "LIVE"
            and existing.currency == record.currency
            and existing.distributable_amount
            == record.distributable_amount,
            "Existing allocation conflict.",
        )

        return {
            "status": "ALREADY_ALLOCATED",
            "allocation_id": existing.pk,
        }

    application = payment.invoice.application

    require(
        application.status == "ENROLLED"
        and application.enrollment_id,
        "Enrollment not finalized.",
    )

    enrollment = application.enrollment
    student = application.applicant

    require(
        student.role == "STUDENT",
        "Invalid student.",
    )

    require(
        enrollment.status in (
            "ENROLLED",
            "IN_PROGRESS",
            "COMPLETED",
        ),
        "Enrollment requires review.",
    )

    if division == "ACADEMIC":

        require(
            enrollment.student_id == student.pk
            and enrollment.level_id == application.level_id
            and enrollment.organization_id
            == application.organization_id
            and enrollment.curriculum_id
            == application.curriculum_id
            and enrollment.academic_year_id
            == application.academic_year_id
            and enrollment.learning_mode
            == application.learning_mode,
            "Academic enrollment mismatch.",
        )

    else:

        require(
            enrollment.user_id == student.pk
            and enrollment.course_id
            == application.policy.course_id,
            "Professional enrollment mismatch.",
        )

    # FTA_ACADEMIC_TERM_ALLOCATION_V1

    if division == "ACADEMIC":

        from academy_finance.models import (
            AcademicPaymentTermSnapshot,
        )

        from academy_finance.services.term_payment_snapshots import (
            validate_term_snapshot,
        )

        mode = enrollment.learning_mode

        snapshot = AcademicPaymentTermSnapshot.objects.filter(
            payment_id=payment.pk
        ).first()

        if snapshot is None:
            raise FinanceError(
                "Payment-time term appointment snapshot missing."
            )

        validate_term_snapshot(snapshot)

        require(
            snapshot.level_id == enrollment.level_id
            and snapshot.student_id == student.pk
            and snapshot.currency == record.currency
            and snapshot.environment == "LIVE"
            and snapshot.learning_mode == mode
            and snapshot.verified_at == payment.verified_at,
            "Term appointment snapshot mismatch.",
        )

        # FTA_LATE_APPOINTMENT_V1
        appointments = snapshot.appointments

        if estimate and mode == "LIVE_TEACHER":
            from .late_term_appointments import estimated_appointments

            appointments = estimated_appointments(
                snapshot=snapshot
            )

        context = {
            "learning_mode": mode,
            "teacher_ids": sorted({
                item["teacher_id"]
                for item in appointments
            }),
            "term_appointments": appointments,
        }

    else:

        from .professional_live_snapshot import load_context
        context = load_context(payment, enrollment)

        mode = context["learning_mode"]

    policy = CommissionPolicy.objects.filter(
        division=division,
        learning_mode=mode,
        is_active=True,
    ).first()

    require(
        policy is not None,
        "Active commission policy missing.",
    )

    approved = {
        "SELF_PACED": (
            Decimal("15.00"),
            Decimal("0.00"),
        ),
        "LIVE_TEACHER": (
            Decimal("10.00"),
            Decimal("30.00"),
        ),
    }

    require(
        mode in approved
        and (
            policy.referral_percentage,
            policy.teacher_percentage,
        ) == approved[mode],
        "Commission policy mismatch.",
    )

    attribution = ReferralAttribution.objects.filter(
        student=student,
        is_eligible=True,
        attributed_at__lte=payment.verified_at,
        partner__status="ACTIVE",
        partner__approved_at__lte=payment.verified_at,
        partner__user__is_active=True,
        partner__user__is_email_verified=True,
    ).exclude(
        partner__user=student
    ).first()

    if division == "ACADEMIC":

        from academy_finance.services.academic_term_commissions import (
            calculate_academic_term_allocation,
        )

        result = calculate_academic_term_allocation(
            gross_amount=record.gross_amount,
            processing_fee=calculation_fee,
            referral_percentage=policy.referral_percentage,
            teacher_percentage=policy.teacher_percentage,
            learning_mode=mode,
            referral_eligible=attribution is not None,
            term_appointments=context["term_appointments"],
        )

    else:

        result = calculate_allocation(
            gross_amount=record.gross_amount,
            processing_fee=calculation_fee,
            referral_percentage=policy.referral_percentage,
            teacher_percentage=policy.teacher_percentage,
            learning_mode=mode,
            referral_eligible=attribution is not None,
            teacher_ids=context["teacher_ids"],
        )

    if estimate:
        return {
            **result,
            "status": "ESTIMATED",
            "payment_id": payment.pk,
            "referral_owner_id": (
                attribution.partner.user_id
                if attribution else None
            ),
            "allocation_authorized": False,
            "withdrawal_authorized": False,
        }

    if apply:
        from .live_pending import post_pending
        return post_pending(record=record, payment=payment, student=student,
            policy=policy, attribution=attribution, context=context,
            result=result, division=division, mode=mode)

    return {
        "status": "PREVIEW",
        "payment_id": payment.pk,
        "division": division,
        "learning_mode": mode,
        "policy_id": policy.pk,
        "teacher_ids": context["teacher_ids"],
        "allocation_authorized": False,
        **result,
    }

# FTA_ESTIMATED_EARNINGS_V1
