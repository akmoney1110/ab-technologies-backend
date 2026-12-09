from django.utils import timezone

from academy_finance.services.ledger import FinanceError

from academy_finance.services.payment_queue import (
    payment_field,
)

from academy_finance.services.teacher_entitlements import (
    resolve_teacher_context,
)

from academy_finance.services.policies import (
    resolve_commission_policy,
)


def require_match(name, first, second):

    if first != second:
        raise FinanceError(
            f"Payment context mismatch: {name}."
        )


def resolve_payment_context(
    *,
    payment,
    test_version=1,
):

    field = payment_field(payment)

    payment = type(payment).objects.get(
        pk=payment.pk
    )

    if payment.environment != "TEST":
        raise FinanceError(
            "Live payment context processing is disabled."
        )

    if (
        payment.status != "VERIFIED"
        or not payment.verified_at
        or payment.verified_at > timezone.now()
        or not payment.provider_reference
        or payment.amount <= 0
    ):
        raise FinanceError(
            "Verified test payment required."
        )

    invoice = payment.invoice
    application = invoice.application

    if invoice.status != "PAID":
        raise FinanceError(
            "Payment invoice has not been settled."
        )

    require_match(
        "payment amount",
        payment.amount,
        invoice.amount,
    )

    require_match(
        "payment currency",
        payment.currency,
        invoice.currency,
    )

    require_match(
        "quote application",
        invoice.quote.application_id,
        application.pk,
    )

    if application.status != "ENROLLED":
        raise FinanceError(
            "Admission enrollment is not finalized."
        )

    if not application.enrollment_id:
        raise FinanceError(
            "Admission has no linked enrollment."
        )

    enrollment = application.enrollment

    if enrollment.status not in (
        "ENROLLED",
        "IN_PROGRESS",
        "COMPLETED",
    ):
        raise FinanceError(
            "Enrollment requires financial review."
        )

    student = application.applicant

    if student.role != "STUDENT":
        raise FinanceError(
            "Invalid student account."
        )

    if field == "academic_payment":

        division = "ACADEMIC"

        require_match(
            "student",
            enrollment.student_id,
            application.applicant_id,
        )

        require_match(
            "academic level",
            enrollment.level_id,
            application.level_id,
        )

        require_match(
            "organization",
            enrollment.organization_id,
            application.organization_id,
        )

        require_match(
            "curriculum",
            enrollment.curriculum_id,
            application.curriculum_id,
        )

        require_match(
            "academic year",
            enrollment.academic_year_id,
            application.academic_year_id,
        )

        require_match(
            "learning mode",
            enrollment.learning_mode,
            application.learning_mode,
        )

    else:

        division = "PROFESSIONAL"

        require_match(
            "student",
            enrollment.user_id,
            application.applicant_id,
        )

        require_match(
            "professional course",
            enrollment.course_id,
            application.policy.course_id,
        )

    teacher_context = resolve_teacher_context(
        enrollment=enrollment
    )

    policy = resolve_commission_policy(
        division=division,
        learning_mode=teacher_context["learning_mode"],
        environment="TEST",
        test_version=test_version,
    )

    return {
        "schema": 1,
        "environment": "TEST",
        "division": division,
        "payment_id": payment.pk,
        "payment_reference": str(payment.reference),
        "provider_reference": payment.provider_reference,
        "invoice_id": invoice.pk,
        "application_id": application.pk,
        "student_id": student.pk,
        "enrollment_id": enrollment.pk,
        "currency": payment.currency,
        "gross_amount": str(payment.amount),
        "learning_mode": teacher_context["learning_mode"],
        "teacher_ids": teacher_context["teacher_ids"],
        "assignment_ids": teacher_context["assignment_ids"],
        "programme_context": teacher_context,
        "policy_id": policy.pk,
        "policy_version": policy.version,
        "referral_percentage": str(
            policy.referral_percentage
        ),
        "teacher_percentage": str(
            policy.teacher_percentage
        ),
    }
