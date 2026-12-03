"""Official institutional receipt issuance.

Academy receipts are issued from verified live settlement.
Professional receipt issuance remains disabled until its
settlement authority has been integrated.
"""

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from learning.admission_billing_models import (
    AcademyPaymentTransaction,
    AcademyInvoice,
)

from learning.admission_models import (
    AdmissionApplication,
    StudentIdentity,
)

from learning.institutional_document_models import (
    InstitutionalDocument,
    InstitutionalDocumentSequence,
)

from learning.services.tuition_clearance import summary


def require_receipt_configuration():

    if not getattr(
        settings,
        "ACADEMY_DOCUMENT_RECEIPTS_ENABLED",
        False,
    ):
        raise ValidationError("Receipt issuance disabled.")

    if getattr(
        settings,
        "ACADEMY_PAYMENT_SANDBOX_ENABLED",
        True,
    ):
        raise ValidationError(
            "Official receipts are unavailable in sandbox mode."
        )

    if not getattr(
        settings,
        "ACADEMY_LIVE_SETTLEMENT_ENABLED",
        False,
    ):
        raise ValidationError(
            "Live settlement is not enabled."
        )

    if getattr(
        settings,
        "ACADEMY_PAID_FIXTURE_TEST_ENABLED",
        False,
    ):
        raise ValidationError(
            "Official receipts cannot be issued in fixture mode."
        )


def issue_receipt(*, user, division, reference):

    require_receipt_configuration()

    if division not in ("ACADEMY", "PROFESSIONAL"):
        raise ValidationError("Invalid division.")

    if division == "PROFESSIONAL":
        raise ValidationError(
            "Professional receipt settlement is not enabled."
        )

    return issue_academy_receipt(
        user=user,
        reference=reference,
    )


@transaction.atomic
def issue_academy_receipt(*, user, reference):

    require_receipt_configuration()

    candidate = AcademyPaymentTransaction.objects.filter(
        reference=reference,
        invoice__application__applicant=user,
    ).first()

    if candidate is None:
        raise ValidationError("Payment transaction not found.")

    # Use the same application/invoice/payment lock order
    # as the existing payment settlement engine.
    app = AdmissionApplication.objects.select_for_update().get(
        pk=candidate.invoice.application_id,
    )

    invoice = AcademyInvoice.objects.select_for_update().get(
        pk=candidate.invoice_id,
    )

    payment = (
        AcademyPaymentTransaction.objects
        .select_for_update()
        .get(pk=candidate.pk)
    )

    if app.applicant_id != user.pk:
        raise ValidationError("Payment ownership mismatch.")

    if invoice.application_id != app.pk:
        raise ValidationError("Invoice ownership mismatch.")

    if payment.invoice_id != invoice.pk:
        raise ValidationError("Payment invoice mismatch.")

    if (
        payment.environment != "LIVE"
        or payment.status != "VERIFIED"
        or invoice.status != "PAID"
        or not payment.provider_reference
        or not payment.verified_at
        or not payment.checkout_reference
        or payment.amount != invoice.amount
        or payment.currency != invoice.currency
        or payment.amount <= 0
        or payment.currency not in ("NGN", "USD")
        or payment.provider not in ("PAYSTACK", "FLUTTERWAVE")
    ):
        raise ValidationError(
            "Verified live settlement is required."
        )

    from .academy_settlement_evidence import (
        require_settlement_evidence,
    )

    settlement_evidence = require_settlement_evidence(payment)

    existing = InstitutionalDocument.objects.filter(
        academy_payment=payment,
    ).first()

    if existing:

        if (
            existing.owner_id != user.pk
            or existing.academy_application_id != app.pk
            or existing.kind != "RCT"
        ):
            raise ValidationError(
                "Receipt ownership requires review."
            )

        if existing.revoked_at:
            raise ValidationError(
                "This receipt has been revoked."
            )

        return existing

    account = summary(app)

    if not account or not account["initial_verified"]:
        raise ValidationError(
            "Tuition account requires reconciliation."
        )

    if invoice.installment == 2 and not account["cleared"]:
        raise ValidationError(
            "Final installment requires reconciliation."
        )

    identity = StudentIdentity.objects.filter(
        user=user,
    ).first()

    year = timezone.localdate().year

    sequence, _ = (
        InstitutionalDocumentSequence.objects.get_or_create(
            year=year,
            kind="RCT",
        )
    )

    sequence = (
        InstitutionalDocumentSequence.objects
        .select_for_update()
        .get(pk=sequence.pk)
    )

    sequence.last_number += 1

    sequence.save(
        update_fields=["last_number"]
    )

    number = (
        f"FTA-RCT-{year}-"
        f"{sequence.last_number:06d}"
    )

    applicant_name = (
        str(getattr(user, "full_name", "") or "").strip()
        or user.get_full_name()
        or user.get_username()
    )

    snapshot = {
        "schema_version": 1,
        "settlement_evidence_id": settlement_evidence.pk,
        "division": "ACADEMY",
        "document_type": "PAYMENT_RECEIPT",
        "application_reference": str(app.reference),
        "invoice_reference": str(invoice.reference),
        "payment_reference": str(payment.reference),
        "provider_reference": payment.provider_reference,
        "applicant_name": applicant_name,
        "student_number": (
            identity.number if identity else None
        ),
        "programme": app.level.name,
        "learning_mode": app.learning_mode,
        "provider": payment.provider,
        "environment": payment.environment,
        "payment_status": "VERIFIED",
        "payment_plan": invoice.plan,
        "installment": invoice.installment,
        "currency": payment.currency,
        "amount": str(payment.amount),
        "verified_at": payment.verified_at.isoformat(),
        "total_tuition": account["total"],
        "total_paid": account["paid"],
        "outstanding_balance": account["balance"],
        "financially_cleared": account["cleared"],
        "account_snapshot_at": timezone.now().isoformat(),
        "signatory_role": "Director",
        "notice": (
            "Acknowledgment of verified tuition payment. "
            "This document does not independently establish "
            "academic enrollment or examination eligibility."
        ),
    }

    return InstitutionalDocument.objects.create(
        owner=user,
        academy_application=app,
        academy_payment=payment,
        kind="RCT",
        number=number,
        snapshot=snapshot,
    )
