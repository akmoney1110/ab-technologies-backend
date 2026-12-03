import json
import logging

from django.http import HttpResponse, JsonResponse
from django.core.exceptions import RequestDataTooBig
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from learning.admission_billing_models import (
    AcademyPaymentTransaction,
)

from learning.admission_webhook_api import (
    payment_webhook as academy_webhook,
)

from .views import PaystackWebhookView, ProposalPayment

logger = logging.getLogger(__name__)

MAX_BODY_SIZE = 262144

proposal_webhook = PaystackWebhookView.as_view()


@csrf_exempt
@require_POST
def unified_paystack_webhook(request):

    try:
        raw = request.body

    except RequestDataTooBig:
        return HttpResponse(status=413)

    if len(raw) > MAX_BODY_SIZE:
        return HttpResponse(status=413)

    try:
        event = json.loads(raw)

        if not isinstance(event, dict):
            raise ValueError("Invalid event")

        event_name = event.get("event")

        if not isinstance(event_name, str):
            raise ValueError("Invalid event type")

        data = event.get("data")

        if not isinstance(data, dict):
            raise ValueError("Invalid event data")

    except (ValueError, TypeError, UnicodeError):
        return JsonResponse(
            {"error": "Invalid webhook payload"},
            status=400,
        )

    if event_name != "charge.success":
        return HttpResponse(status=200)

    reference = data.get("reference")

    if (
        not isinstance(reference, str)
        or not reference
        or len(reference) > 255
    ):
        return JsonResponse(
            {"error": "Invalid payment reference"},
            status=400,
        )

    try:
        academy_exists = (
            AcademyPaymentTransaction.objects.filter(
                provider="PAYSTACK",
                checkout_reference=reference,
            ).exists()
        )

        proposal_exists = (
            ProposalPayment.objects.filter(
                transaction_reference=reference,
            ).exists()
        )

        # Never settle an ambiguous transaction.
        if academy_exists and proposal_exists:

            logger.critical(
                "Payment reference collision: %s",
                reference,
            )

            return JsonResponse(
                {"error": "Payment requires reconciliation"},
                status=503,
            )

        if academy_exists:

            # Academy handler authenticates the webhook
            # and independently verifies the transaction.
            return academy_webhook(
                request,
                provider="paystack",
            )

        if proposal_exists:

            # Preserve the existing proposal payment engine.
            # Its original signature validation remains active.
            return proposal_webhook(request)

        # Unknown transactions do not modify either system.
        return HttpResponse(status=200)

    except Exception:

        logger.exception(
            "Unified Paystack webhook processing failed."
        )

        return JsonResponse(
            {"error": "Temporary processing failure"},
            status=503,
        )
