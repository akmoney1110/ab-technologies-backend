from collections.abc import Mapping
from django.urls import path
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError, NotFound
from .withdrawal_api import FinanceEndpoint
from .models import FinanceWallet
from .services.ledger import FinanceError
from .services.wallet_conversion import quote, convert

class Conversion(FinanceEndpoint):
    def post(self, request, wallet_id):
        if not isinstance(request.data, Mapping):
            raise ValidationError('Invalid request.')
        try:
            if self.action == 'quote':
                return Response(quote(request.user,wallet_id,request.data.get('amount')))
            self.pin(request)
            return Response(convert(request.user,wallet_id,request.data.get('token'),request.data.get('request_id')))
        except FinanceError as exc:
            raise ValidationError(str(exc))
        except FinanceWallet.DoesNotExist:
            raise NotFound('Wallet unavailable.')

urlpatterns = [path('conversion/<int:wallet_id>/'+a+'/',Conversion.as_view(action=a)) for a in ('quote','execute')]
