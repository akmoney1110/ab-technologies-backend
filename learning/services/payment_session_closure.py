import logging

from django.core.exceptions import ValidationError
from django.db import transaction

from learning.admission_billing_models import (
    AcademyPaymentTransaction as Payment,
)

from learning.services.admission_gateway import call, verify

logger = logging.getLogger(__name__)


def close_payment_session(*, user, reference):

    payment = Payment.objects.filter(
        reference=reference,
        invoice__application__applicant=user,
    ).first()

    if not payment:
        raise ValidationError("Payment transaction not found.")

    if payment.provider != "FLUTTERWAVE":
        raise ValidationError(
            "Checkout closure is unavailable for this provider."
        )

    if payment.environment not in ("TEST", "LIVE"):
        raise ValidationError(
            "This transaction requires administrator review."
        )

    # Always reconcile before attempting closure.
    payment = verify(user, reference)

    if payment.status == "VERIFIED":
        return {
            "result": "ALREADY_PAID",
            "message": "Your payment has already been confirmed.",
        }

    if payment.status != "PENDING":
        raise ValidationError(
            "This payment session is not eligible for closure."
        )

    if not payment.checkout_url:
        raise ValidationError(
            "The checkout link is unavailable or already closed. "
            "Payment reconciliation is required."
        )

    checkout_url = payment.checkout_url

    response = call(
        "FLUTTERWAVE",
        "POST",
        "/payments/link/disable",
        {"link": checkout_url},
        environment=payment.environment,
    )

    if (
        response.get("status") != "success"
        or response.get("data") is not True
    ):
        raise ValidationError(
            "The provider has not confirmed checkout closure. "
            "Do not initiate another payment."
        )

    with transaction.atomic():

        current = Payment.objects.select_for_update().get(
            pk=payment.pk
        )

        if current.status == "VERIFIED":
            return {
                "result": "ALREADY_PAID",
                "message": "Your payment has been confirmed.",
            }

        if (
            current.status == "PENDING"
            and current.checkout_url == checkout_url
        ):
            current.checkout_url = ""

            current.save(
                update_fields=["checkout_url"]
            )

    logger.info(
        "Flutterwave checkout disabled: %s",
        payment.reference,
    )

    # Closing a link is not evidence that a bank payment failed.
    # Keep unresolved transactions protected.
    try:
        payment = verify(user, reference)

    except ValidationError:
        payment.refresh_from_db()

    if payment.status == "VERIFIED":
        return {
            "result": "ALREADY_PAID",
            "message": "Your payment has been confirmed.",
        }

    return {
        "result": "CHECKOUT_CLOSED",
        "reference": str(payment.reference),
        "status": payment.status,
        "message": (
            "Your checkout has been closed. Any outstanding "
            "bank payment must be reconciled before another "
            "payment can be initiated."
        ),
    }
