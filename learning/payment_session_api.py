from django.core.exceptions import (
    ValidationError as DjangoValidationError,
)

from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from learning.admission_api import Base

from learning.services.payment_session_closure import (
    close_payment_session,
)


class ClosePaymentSession(Base):

    def post(self, request, reference):

        try:
            result = close_payment_session(
                user=request.user,
                reference=reference,
            )

        except DjangoValidationError as exc:
            raise ValidationError(exc.messages)

        return Response(result)
