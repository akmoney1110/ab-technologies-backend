from django.db import transaction
from django.utils import timezone

from academy_finance.models import (
    PaymentAllocationJob,
)

from academy_finance.services.ledger import (
    FinanceError,
)


def payment_field(payment):

    if payment._meta.app_label != "learning":
        raise FinanceError(
            "Unsupported payment application."
        )

    mapping = {
        "AcademyPaymentTransaction": "academic_payment",
        "ProfessionalPaymentTransaction": "professional_payment",
    }

    field = mapping.get(
        payment._meta.object_name
    )

    if not field or not payment.pk:
        raise FinanceError(
            "Unsupported payment transaction."
        )

    return field


@transaction.atomic
def enqueue_test_payment(*, payment):

    field = payment_field(payment)

    payment = (
        type(payment).objects
        .select_for_update()
        .get(pk=payment.pk)
    )

    if payment.environment != "TEST":
        raise FinanceError(
            "Live allocation queue is not enabled."
        )

    if (
        payment.status != "VERIFIED"
        or payment.invoice.status != "PAID"
        or not payment.verified_at
        or payment.verified_at > timezone.now()
        or not payment.provider_reference
        or payment.amount <= 0
        or payment.amount != payment.invoice.amount
        or payment.currency != payment.invoice.currency
    ):
        raise FinanceError(
            "Verified test payment required."
        )

    if payment.currency not in ("NGN", "USD"):
        raise FinanceError(
            "Unsupported payment currency."
        )

    if payment.provider not in (
        "PAYSTACK",
        "FLUTTERWAVE",
    ):
        raise FinanceError(
            "Unsupported payment provider."
        )

    snapshot = {
        "schema": 1,
        "payment_reference": str(payment.reference),
        "invoice_id": payment.invoice_id,
        "provider": payment.provider,
        "provider_reference": payment.provider_reference,
        "amount": str(payment.amount),
        "currency": payment.currency,
        "environment": payment.environment,
        "verified_at": payment.verified_at.isoformat(),
        "division": (
            "ACADEMIC"
            if field == "academic_payment"
            else "PROFESSIONAL"
        ),
    }

    job, created = (
        PaymentAllocationJob.objects.get_or_create(
            **{field: payment},
            defaults={
                "environment": "TEST",
                "status": "PENDING",
                "context_snapshot": snapshot,
                "next_attempt_at": timezone.now(),
            }
        )
    )

    if (
        job.environment != "TEST"
        or job.context_snapshot != snapshot
    ):
        raise FinanceError(
            "Payment allocation context has changed."
        )

    return job, created


@transaction.atomic
def process_test_job(
    *,
    job_id,
    learning_mode,
    policy_id,
    processing_fee,
    teacher_ids,
):

    from academy_finance.services.allocation import (
        allocate_test_payment,
    )

    job = (
        PaymentAllocationJob.objects
        .select_for_update()
        .get(pk=job_id)
    )

    if job.environment != "TEST":
        raise FinanceError(
            "Live allocation is disabled."
        )

    if job.status == "COMPLETED":
        return job, False

    if job.status not in (
        "PENDING",
        "REVIEW",
        "FAILED",
    ):
        raise FinanceError(
            "Job cannot currently be processed."
        )

    payment = (
        job.academic_payment
        or job.professional_payment
    )

    division = (
        "ACADEMIC"
        if job.academic_payment_id
        else "PROFESSIONAL"
    )

    job.status = "PROCESSING"
    job.attempts += 1
    job.processing_started_at = timezone.now()
    job.last_error = ""

    job.save(update_fields=[
        "status",
        "attempts",
        "processing_started_at",
        "last_error",
        "updated_at",
    ])

    try:

        # Revalidate payment and original queue context.
        enqueue_test_payment(payment=payment)

        with transaction.atomic():

            allocation, created = allocate_test_payment(
                payment=payment,
                division=division,
                learning_mode=learning_mode,
                policy_id=policy_id,
                processing_fee=processing_fee,
                teacher_ids=teacher_ids,
            )

    except FinanceError as exc:

        job.status = "REVIEW"
        job.last_error = str(exc)[:1000]
        job.next_attempt_at = None

        job.save(update_fields=[
            "status",
            "last_error",
            "next_attempt_at",
            "updated_at",
        ])

        return job, False

    job.allocation = allocation
    job.status = "COMPLETED"
    job.completed_at = timezone.now()
    job.next_attempt_at = None
    job.last_error = ""

    job.save(update_fields=[
        "allocation",
        "status",
        "completed_at",
        "next_attempt_at",
        "last_error",
        "updated_at",
    ])

    return job, True
