from django.conf import settings
from django.core.exceptions import ValidationError as DjangoValidationError

from rest_framework import serializers
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from .professional_admission_api import ProfessionalBase
from .professional_payment_models import ProfessionalPaymentTransaction
from .services import professional_gateway
from .services import professional_live_gateway
from .services.professional_activation import activate_official


class Input(serializers.Serializer):

    provider = serializers.ChoiceField(
        choices=["PAYSTACK", "FLUTTERWAVE"]
    )


class Checkout(ProfessionalBase):

    def post(self, request, reference):

        serializer = Input(data=request.data)
        serializer.is_valid(raise_exception=True)

        live = getattr(
            settings,
            "ACADEMY_PROFESSIONAL_LIVE_SETTLEMENT_ENABLED",
            False,
        ) is True

        gateway = (
            professional_live_gateway
            if live else professional_gateway
        )

        try:

            payment, url = gateway.start(
                request.user,
                reference,
                **serializer.validated_data,
            )

        except DjangoValidationError as exc:
            raise ValidationError(exc.messages)

        return Response({
            "reference": str(payment.reference),
            "checkout_url": url,
            "status": payment.status,
            "sandbox": not live,
        })


class Verify(ProfessionalBase):

    def post(self, request, reference):

        payment = ProfessionalPaymentTransaction.objects.filter(
            reference=reference,
            invoice__application__applicant=request.user,
        ).first()

        if payment is None:
            raise ValidationError("Transaction unavailable.")

        live = payment.environment == "LIVE"

        gateway = (
            professional_live_gateway
            if live else professional_gateway
        )

        try:

            payment = gateway.verify(
                request.user,
                reference,
            )

        except DjangoValidationError as exc:
            raise ValidationError(exc.messages)

        enrollment = None
        activation_pending = False

        if live and payment.status == "VERIFIED":

            try:

                enrollment = activate_official(
                    user=request.user,
                    reference=payment.invoice.application.reference,
                )

            except DjangoValidationError:

                # Settlement remains recorded even if
                # enrollment requires administrative action.
                activation_pending = True

        return Response({
            "reference": str(payment.reference),
            "status": payment.status,
            "sandbox": not live,
            "enrollment_id": enrollment.pk if enrollment else None,
            "enrollment_activated": enrollment is not None,
            "activation_pending": activation_pending,
        })
