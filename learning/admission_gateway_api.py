from django.conf import settings
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework import serializers
from learning.admission_api import Base
from learning.services.admission_gateway import start, verify

class ProviderInput(serializers.Serializer):
    provider=serializers.ChoiceField(choices=['PAYSTACK','FLUTTERWAVE'])

class Checkout(Base):

    def post(self, request, reference):

        self.require_enabled()

        # Academy checkout must never fall back to TEST mode.
        if (
            getattr(
                settings,
                "ACADEMY_PAYMENT_SANDBOX_ENABLED",
                True
            )
            or not getattr(
                settings,
                "ACADEMY_LIVE_SETTLEMENT_ENABLED",
                False
            )
        ):
            raise ValidationError(
                "Live payments are currently unavailable. "
                "Please try again shortly."
            )

        serializer = ProviderInput(data=request.data)
        serializer.is_valid(raise_exception=True)

        provider = serializer.validated_data["provider"]

        try:
            payment, checkout_url = start(
                request.user,
                reference,
                provider,
            )

        except DjangoValidationError as exc:
            raise ValidationError(exc.messages)

        if payment.environment != "LIVE":
            raise ValidationError(
                "The payment gateway returned a non-live "
                "transaction. Checkout has been stopped."
            )

        return Response({
            "reference": str(payment.reference),
            "checkout_reference": payment.checkout_reference,
            "checkout_url": checkout_url,
            "provider": payment.provider,
            "environment": payment.environment,
            "sandbox": False,
            "status": payment.status,
            "amount": str(payment.amount),
            "currency": payment.currency,
        })


from learning.services.tuition_clearance import summary


class VerifyPayment(Base):

    def post(self, request, reference):

        try:
            p = verify(request.user, reference)

        except DjangoValidationError as exc:
            raise ValidationError(exc.messages)

        p.refresh_from_db()

        invoice = p.invoice
        app = invoice.application

        sandbox = p.environment == "TEST"

        account = summary(app)

        enrolled = (
            app.status == "ENROLLED"
            and app.enrollment_id is not None
        )

        cleared = bool(account and account["cleared"])

        settled = (
            p.environment == "LIVE"
            and p.status == "VERIFIED"
            and invoice.status == "PAID"
            and bool(p.provider_reference)
            and p.verified_at is not None
        )

        result = "PENDING"
        title = "Payment pending"
        message = "Awaiting payment provider confirmation."

        if settled:

            if invoice.installment == 1 and not enrolled:
                result = "ACTIVATION_PENDING"
                title = "Payment received"
                message = "Your enrollment is being processed."

            else:
                result = "SUCCESS"
                title = "Payment successful"

                if invoice.installment == 2:
                    message = "Your outstanding tuition payment has been confirmed."
                else:
                    message = "Your tuition payment has been confirmed and enrollment is active."

        elif p.status == "FAILED":

            result = "FAILED"
            title = "Payment unsuccessful"
            message = "Your payment was unsuccessful. Your existing academic access remains unchanged."

        elif (
            sandbox
            and p.status == "REVIEW"
            and p.verified_at
            and p.provider_reference
        ):

            if invoice.status == "VOID":
                result = "REVIEW"
                title = "Payment requires reconciliation"
                message = (
                    "Your test payment was confirmed against "
                    "an invoice that is no longer active. "
                    "No academic access has been granted."
                )
            else:
                result = "TEST_SUCCESS"
                title = "Test payment successful"
                message = (
                    "Sandbox payment confirmed. "
                    "No real tuition has been settled."
                )

        elif p.status == "REVIEW":

            result = "REVIEW"
            title = "Payment under review"
            message = "Your transaction requires reconciliation. Do not repeat this payment yet."

        return Response({
            "reference": str(p.reference),
            "invoice_reference": str(invoice.reference),
            "application_reference": str(app.reference),

            "status": p.status,
            "result": result,
            "title": title,
            "message": message,

            "provider": p.provider,
            "environment": p.environment,
            "sandbox": sandbox,

            "amount": str(p.amount),
            "currency": p.currency,
            "plan": invoice.plan,
            "installment": invoice.installment,

            "payment_confirmed": settled,
            "invoice_status": invoice.status,

            "application_status": app.status,
            "enrollment_activated": enrolled,
            "enrollment_id": app.enrollment_id,

            "learning_mode": app.learning_mode,
            "academic_level": str(app.level),

            "tuition": account,

            "access": {
                "enrollment_active": enrolled,
                "financial_clearance": cleared,
                "overall_exam_financially_eligible": (
                    enrolled and cleared
                ),
            },

            "verified_at": (
                p.verified_at.isoformat()
                if p.verified_at else None
            ),
        })
