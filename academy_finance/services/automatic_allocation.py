from django.db import transaction
from django.utils import timezone

from academy_finance.models import PaymentAllocationJob

from academy_finance.services.ledger import (
    FinanceError,
    money,
)

from academy_finance.services.payment_context import (
    resolve_payment_context,
)

from academy_finance.services.payment_queue import (
    enqueue_test_payment,
    process_test_job,
)


def process_automatic_test_payment(
    *,
    payment,
    processing_fee,
    test_version=1,
):

    job, created = enqueue_test_payment(
        payment=payment
    )

    return process_automatic_test_job(
        job_id=job.pk,
        processing_fee=processing_fee,
        test_version=test_version,
    )


@transaction.atomic
def process_automatic_test_job(
    *,
    job_id,
    processing_fee,
    test_version=1,
):

    job = (
        PaymentAllocationJob.objects
        .select_for_update()
        .get(pk=job_id)
    )

    if job.environment != "TEST":
        raise FinanceError(
            "Live automatic allocation is disabled."
        )

    if job.status == "COMPLETED":
        return job, False

    if job.status not in (
        "PENDING",
        "REVIEW",
        "FAILED",
    ):
        raise FinanceError(
            "Job is not eligible for processing."
        )

    payment = (
        job.academic_payment
        or job.professional_payment
    )

    try:

        context = resolve_payment_context(
            payment=payment,
            test_version=test_version,
        )

        fee = money(processing_fee)

        if fee < 0 or fee > payment.amount:
            raise FinanceError(
                "Invalid processing fee."
            )

    except FinanceError as exc:

        job.status = "REVIEW"
        job.attempts += 1
        job.last_error = str(exc)[:1000]
        job.processing_started_at = timezone.now()
        job.next_attempt_at = None

        job.save(update_fields=[
            "status",
            "attempts",
            "last_error",
            "processing_started_at",
            "next_attempt_at",
            "updated_at",
        ])

        return job, False

    completed, changed = process_test_job(
        job_id=job.pk,
        learning_mode=context["learning_mode"],
        policy_id=context["policy_id"],
        processing_fee=fee,
        teacher_ids=context["teacher_ids"],
    )

    if changed:

        allocation = completed.allocation

        snapshot = dict(
            allocation.policy_snapshot
        )

        snapshot["resolved_payment_context"] = context

        allocation.policy_snapshot = snapshot

        allocation.save(
            update_fields=["policy_snapshot"]
        )

    return completed, changed
