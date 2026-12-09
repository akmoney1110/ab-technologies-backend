import logging
from copy import deepcopy

from django.apps import apps
from django.conf import settings
from django.db import transaction

logger = logging.getLogger(__name__)


PAYMENT_MODELS = {
    "ACADEMIC": "AcademyPaymentTransaction",
    "PROFESSIONAL": "ProfessionalPaymentTransaction",
}


def capture_after_settlement(
    *,
    division,
    payment_id,
    response,
):

    if not getattr(
        settings,
        "ACADEMY_FINANCIAL_EVIDENCE_CAPTURE_ENABLED",
        False,
    ):
        return False

    try:

        from academy_finance.services.financial_evidence import (
            capture_financial_evidence,
        )

        model_name = PAYMENT_MODELS[division]

        Payment = apps.get_model(
            "learning",
            model_name,
        )

        payment = Payment.objects.get(
            pk=payment_id
        )

        record, created = capture_financial_evidence(
            payment=payment,
            response=response,
        )

        logger.info(
            "Financial evidence %s: %s payment %s",
            "captured" if created else "already captured",
            division,
            payment_id,
        )

        return True

    except Exception:

        logger.exception(
            "Financial capture deferred: %s payment %s",
            division,
            payment_id,
        )

        return False


def schedule_financial_capture(
    *,
    payment,
    response,
):

    if not getattr(
        settings,
        "ACADEMY_FINANCIAL_EVIDENCE_CAPTURE_ENABLED",
        False,
    ):
        return False

    if (
        payment.environment != "LIVE"
        or payment.status != "VERIFIED"
        or payment.pk is None
    ):
        return False

    label = payment._meta.label_lower

    if label == "learning.academypaymenttransaction":

        division = "ACADEMIC"

    elif label == "learning.professionalpaymenttransaction":

        division = "PROFESSIONAL"

    else:

        return False

    if not isinstance(response, dict):

        return False

    data = response.get("data")

    if not isinstance(data, dict):

        return False

    allowed_fields = (
        "id",
        "status",
        "domain",
        "reference",
        "tx_ref",
        "amount",
        "currency",
        "fees",
        "app_fee",
        "merchant_fee",
        "charged_amount",
        "amount_settled",
    )

    sanitized_response = deepcopy({
        "status": response.get("status"),
        "data": {
            key: data[key]
            for key in allowed_fields
            if key in data
        },
    })

    payment_id = payment.pk

    transaction.on_commit(
        lambda: capture_after_settlement(
            division=division,
            payment_id=payment_id,
            response=sanitized_response,
        ),
        robust=True,
    )

    return True
