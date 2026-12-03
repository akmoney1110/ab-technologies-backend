from hmac import compare_digest

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction

from learning.models import (
    InstitutionalDocument,
    InstitutionalDocumentAuthorization,
)

from .institutional_authorization import document_fingerprint
from .institutional_private_assets import private_assets
from .institutional_branding import verification_url
from .institutional_receipt_pdf import render_receipt_pdf
from .academy_settlement_evidence import require_settlement_evidence


def validate_receipt(doc):

    if (
        doc.kind != "RCT"
        or doc.revoked_at
        or not doc.academy_payment_id
        or not doc.academy_application_id
    ):
        raise ValidationError("Receipt unavailable.")

    payment = doc.academy_payment
    invoice = payment.invoice
    app = invoice.application

    if (
        doc.owner_id != app.applicant_id
        or doc.academy_application_id != app.pk
        or payment.environment != "LIVE"
        or payment.status != "VERIFIED"
        or invoice.status != "PAID"
        or payment.amount != invoice.amount
        or payment.currency != invoice.currency
        or not payment.verified_at
        or not payment.provider_reference
    ):
        raise ValidationError("Receipt settlement unavailable.")

    evidence = require_settlement_evidence(payment)

    expected = {
        "division": "ACADEMY",
        "payment_reference": str(payment.reference),
        "application_reference": str(app.reference),
        "invoice_reference": str(invoice.reference),
        "settlement_evidence_id": evidence.pk,
        "provider_reference": payment.provider_reference,
        "provider": payment.provider,
        "environment": "LIVE",
        "payment_status": "VERIFIED",
        "currency": payment.currency,
        "amount": str(payment.amount),
        "verified_at": payment.verified_at.isoformat(),
        "payment_plan": invoice.plan,
        "installment": invoice.installment,
        "signatory_role": "Director",
    }

    if not isinstance(doc.snapshot, dict) or any(
        doc.snapshot.get(key) != value
        for key, value in expected.items()
    ):
        raise ValidationError("Receipt integrity mismatch.")

    approval = (
        InstitutionalDocumentAuthorization.objects
        .filter(document=doc)
        .first()
    )

    if not approval:
        raise ValidationError(
            "Receipt is awaiting Director authorization."
        )

    if not compare_digest(
        approval.fingerprint,
        document_fingerprint(doc),
    ):
        raise ValidationError("Receipt authorization mismatch.")

    return approval


@transaction.atomic
def download_receipt(*, user, reference):

    required = (
        "ACADEMY_DOCUMENT_RECEIPTS_ENABLED",
        "ACADEMY_DOCUMENT_DOWNLOADS_ENABLED",
        "ACADEMY_DOCUMENT_OFFICIAL_RENDERING_ENABLED",
        "ACADEMY_DOCUMENT_VERIFICATION_ENABLED",
    )

    if not all(
        getattr(settings, key, False)
        for key in required
    ):
        raise ValidationError("Receipt downloads unavailable.")

    if not user.is_authenticated or not user.is_active:
        raise ValidationError("Receipt unavailable.")

    doc = (
        InstitutionalDocument.objects
        .select_for_update()
        .filter(
            reference=reference,
            owner=user,
            kind="RCT",
            revoked_at__isnull=True,
        )
        .first()
    )

    if not doc:
        raise ValidationError("Receipt unavailable.")

    validate_receipt(doc)

    assets = private_assets("ACADEMY")
    payload = verification_url(doc)

    return render_receipt_pdf(
        doc,
        assets,
        payload,
    )
