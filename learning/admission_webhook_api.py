import base64
import hashlib
import hmac
import json
import logging
import os
import time

from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from django.core.exceptions import (
    ValidationError,
    RequestDataTooBig,
)

from learning.admission_billing_models import (
    AcademyPaymentTransaction as Payment,
)

from learning.services.admission_gateway import config, verify

logger = logging.getLogger(__name__)

MAX_BODY_SIZE = 262144


def secure_compare(received, expected):
    if not isinstance(received, str) or not expected:
        return False

    return hmac.compare_digest(
        received.encode("utf-8"),
        expected.encode("utf-8"),
    )


def verify_paystack_signature(request, raw, environment):

    modern = request.headers.get("Paystack-Signature", "")

    if modern:
        secret = os.getenv(
            f"PAYSTACK_{environment}_WEBHOOK_SECRET",
            "",
        )

        if not secret:
            return False

        timestamps = []
        signatures = []

        for field in modern.split(","):
            key, separator, value = field.strip().partition("=")

            if not separator:
                continue

            if key == "t":
                timestamps.append(value)

            elif key == "v1":
                _, separator, signature = value.partition(":")

                if separator:
                    signatures.append(signature)

        if len(timestamps) != 1 or not signatures:
            return False

        stamp = timestamps[0]

        try:
            timestamp = int(stamp)

        except ValueError:
            return False

        if abs(time.time() - timestamp) > 300:
            return False

        signed = stamp.encode("utf-8") + b"." + raw

        expected = hmac.new(
            secret.encode("utf-8"),
            signed,
            hashlib.sha512,
        ).hexdigest()

        return any(
            secure_compare(signature, expected)
            for signature in signatures
        )

    # Compatibility with the original Paystack signature.
    key = config("PAYSTACK", environment)

    expected = hmac.new(
        key.encode("utf-8"),
        raw,
        hashlib.sha512,
    ).hexdigest()

    return secure_compare(
        request.headers.get("X-Paystack-Signature", ""),
        expected,
    )


def verify_flutterwave_signature(request, raw, environment):

    secret = os.getenv(
        f"FLUTTERWAVE_{environment}_WEBHOOK_SECRET",
        "",
    )

    if not secret:
        return False

    signature = request.headers.get(
        "flutterwave-signature",
        "",
    )

    if signature:
        expected = base64.b64encode(
            hmac.new(
                secret.encode("utf-8"),
                raw,
                hashlib.sha256,
            ).digest()
        ).decode("ascii")

        return secure_compare(signature, expected)

    # Flutterwave V3 compatibility.
    return secure_compare(
        request.headers.get("verif-hash", ""),
        secret,
    )


@csrf_exempt
@require_POST
def payment_webhook(request, provider):

    if provider not in ("paystack", "flutterwave"):
        return JsonResponse(
            {"error": "Unsupported provider"},
            status=404,
        )

    try:
        raw = request.body

    except RequestDataTooBig:
        return JsonResponse(
            {"error": "Request too large"},
            status=413,
        )

    if len(raw) > MAX_BODY_SIZE:
        return JsonResponse(
            {"error": "Request too large"},
            status=413,
        )

    try:
        event = json.loads(raw)

        if not isinstance(event, dict):
            raise ValueError("Invalid event")

        event_name = event.get("event")
        data = event.get("data")

        if not isinstance(event_name, str):
            raise ValueError("Invalid event type")

        if not isinstance(data, dict):
            raise ValueError("Invalid event data")

    except (ValueError, TypeError, UnicodeError):
        return JsonResponse(
            {"error": "Invalid event"},
            status=400,
        )

    expected_event = (
        "charge.success"
        if provider == "paystack"
        else "charge.completed"
    )

    if event_name != expected_event:
        return JsonResponse(
            {"accepted": True, "ignored": True}
        )

    ref = data.get(
        "reference" if provider == "paystack" else "tx_ref"
    )

    if not isinstance(ref, str) or not ref or len(ref) > 255:
        return JsonResponse(
            {"error": "Invalid transaction reference"},
            status=400,
        )

    payment = Payment.objects.select_related(
        "invoice__application__applicant"
    ).filter(
        checkout_reference=ref,
        provider=provider.upper(),
    ).first()

    # Ignore events belonging to other merchant services.
    if payment is None:
        return JsonResponse({"accepted": True})

    if payment.environment not in ("TEST", "LIVE"):
        return JsonResponse(
            {"error": "Reconciliation required"},
            status=503,
        )

    try:
        if provider == "paystack":
            authenticated = verify_paystack_signature(
                request,
                raw,
                payment.environment,
            )

        else:
            authenticated = verify_flutterwave_signature(
                request,
                raw,
                payment.environment,
            )

        if not authenticated:
            logger.warning(
                "Rejected Academy webhook: provider=%s",
                provider,
            )

            return JsonResponse(
                {"error": "Invalid signature"},
                status=401,
            )

        # Never grant access directly from webhook data.
        # Independently verify through the payment provider.
        result = verify(
            payment.invoice.application.applicant,
            payment.reference,
        )

        result.refresh_from_db()

        if result.status not in ("VERIFIED", "REVIEW"):
            return JsonResponse(
                {"error": "Payment not confirmed"},
                status=503,
            )

        logger.info(
            "Academy webhook processed: payment=%s status=%s",
            result.reference,
            result.status,
        )

        return JsonResponse({"accepted": True})

    except ValidationError:
        logger.warning(
            "Academy webhook awaiting reconciliation: %s",
            payment.reference,
        )

        return JsonResponse(
            {"error": "Reconciliation required"},
            status=503,
        )

    except Exception:
        logger.exception(
            "Academy webhook processing failed: %s",
            payment.reference,
        )

        return JsonResponse(
            {"error": "Temporary processing failure"},
            status=503,
        )
