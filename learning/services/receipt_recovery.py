import logging

from django.conf import settings
from learning.admission_billing_models import (
    AcademyPaymentTransaction,
)
from .institutional_receipts import issue_receipt

logger = logging.getLogger(__name__)


def recover_payment_receipt(payment_id):

    if not getattr(
        settings,
        "ACADEMY_DOCUMENT_RECEIPTS_ENABLED",
        False,
    ):
        return None

    try:
        payment = (
            AcademyPaymentTransaction.objects
            .select_related("invoice__application__applicant")
            .get(pk=payment_id)
        )

        if (
            payment.environment != "LIVE"
            or payment.status != "VERIFIED"
            or payment.invoice.status != "PAID"
        ):
            return None

        document = issue_receipt(
            user=payment.invoice.application.applicant,
            division="ACADEMY",
            reference=payment.reference,
        )

        logger.info(
            "Payment receipt available: %s",
            document.number,
        )

        return document

    except Exception:
        logger.exception(
            "Receipt issuance deferred for payment %s",
            payment_id,
        )

        return None
