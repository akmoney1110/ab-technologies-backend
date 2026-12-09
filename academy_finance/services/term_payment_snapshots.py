from django.db import transaction
from django.utils import timezone
from django.utils.crypto import constant_time_compare

from academy_finance.models import (
    AcademicPaymentTermSnapshot,
)

from academy_finance.services.ledger import FinanceError

from academy_finance.services.financial_evidence import (
    sign_evidence,
)

from academy_finance.services.academic_term_commissions import (
    OFFICIAL_FORM_IDS,
    POLICY_VERSION,
)


def snapshot_payload(snapshot):

    return {
        "schema": 1,
        "payment_id": snapshot.payment_id,
        "level_id": snapshot.level_id,
        "student_id": snapshot.student_id,
        "currency": snapshot.currency,
        "environment": snapshot.environment,
        "learning_mode": snapshot.learning_mode,
        "policy_version": snapshot.policy_version,
        "appointments": snapshot.appointments,
        "verified_at": snapshot.verified_at.isoformat(),
    }


def validate_term_snapshot(snapshot):

    expected = sign_evidence(
        snapshot_payload(snapshot)
    )

    if not constant_time_compare(
        expected,
        snapshot.evidence_digest,
    ):
        raise FinanceError(
            "Academic payment appointment snapshot is invalid."
        )

    return snapshot


@transaction.atomic
def capture_term_payment_snapshot(*, payment):

    from learning.models import (
        AcademyPaymentTransaction,
        AcademicTermAppointment,
    )

    if not isinstance(payment, AcademyPaymentTransaction):
        raise FinanceError("Invalid academic payment.")

    payment = (
        AcademyPaymentTransaction.objects
        .select_for_update()
        .get(pk=payment.pk)
    )

    if (
        payment.environment not in ("TEST", "LIVE")
        or payment.status != "VERIFIED"
        or payment.invoice.status != "PAID"
        or not payment.verified_at
        or payment.verified_at > timezone.now()
        or not payment.provider_reference
        or payment.amount != payment.invoice.amount
        or payment.currency != payment.invoice.currency
    ):
        raise FinanceError(
            "Verified academic tuition payment required."
        )

    application = payment.invoice.application

    if application.level_id not in OFFICIAL_FORM_IDS:
        raise FinanceError(
            "Payment requires official Form mapping."
        )

    existing = AcademicPaymentTermSnapshot.objects.filter(
        payment=payment
    ).first()

    if existing:
        return validate_term_snapshot(existing), False

    mode = application.learning_mode

    if mode not in ("SELF_PACED", "LIVE_TEACHER"):
        raise FinanceError("Invalid academic learning mode.")

    appointments = []

    if mode == "LIVE_TEACHER":

        from django.db.models import Q

        rows = list(
            AcademicTermAppointment.objects
            .select_for_update()
            .filter(
                level_id=application.level_id,
                assigned_at__lte=payment.verified_at,
            )
            .filter(
                Q(ended_at__isnull=True)
                | Q(ended_at__gt=payment.verified_at)
            )
            .order_by("term_number")
        )

        seen = set()

        for row in rows:

            if row.term_number in seen:
                raise FinanceError(
                    "Conflicting historical term appointments."
                )

            seen.add(row.term_number)

            appointments.append({
                "appointment_id": row.pk,
                "term_number": row.term_number,
                "teacher_id": row.teacher_id,
            })

    snapshot = AcademicPaymentTermSnapshot(
        payment=payment,
        level_id=application.level_id,
        student_id=application.applicant_id,
        currency=payment.currency,
        environment=payment.environment,
        learning_mode=mode,
        policy_version=POLICY_VERSION,
        appointments=appointments,
        verified_at=payment.verified_at,
    )

    snapshot.evidence_digest = sign_evidence(
        snapshot_payload(snapshot)
    )

    snapshot.save()

    return snapshot, True
