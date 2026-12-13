from collections.abc import Mapping
from django.urls import path
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError, NotFound
from .usd_withdrawal_api import USDWithdrawal
from .withdrawal_api import recipient_data
from .models import BankRecipient, FinanceWallet
from .services.ledger import FinanceError
from .services.flutterwave_payout import banks
from .services.flutterwave_recipient import register

class CameroonBeneficiary(USDWithdrawal):
    def get(self,request,wallet_id):
        wallet=self.wallet(request,wallet_id)
        try:
            if self.action=='banks':
                return Response(banks('CM'))
            return Response([dict(recipient_data(r),is_verified=r.is_verified) for r in BankRecipient.objects.filter(wallet=wallet,provider='FLUTTERWAVE',is_active=True).order_by('-pk')[:100]])
        except FinanceError as exc:
            raise ValidationError(str(exc))
    def post(self,request,wallet_id):
        if self.action!='register':
            raise NotFound()
        if not isinstance(request.data,Mapping):
            raise ValidationError('Invalid request body.')
        self.wallet(request,wallet_id)
        self.pin(request)
        try:
            row,created=register(user=request.user,wallet_id=wallet_id,bank_code=request.data.get('bank_code'),account_number=request.data.get('account_number'),beneficiary_name=request.data.get('beneficiary_name'))
            return Response(dict(recipient_data(row),is_verified=row.is_verified),status=201 if created else 200)
        except FinanceError as exc:
            raise ValidationError(str(exc))
        except FinanceWallet.DoesNotExist:
            raise NotFound()

urlpatterns=[path('usd/wallets/<int:wallet_id>/cameroon/banks/',CameroonBeneficiary.as_view(action='banks')),path('usd/wallets/<int:wallet_id>/cameroon/beneficiaries/',CameroonBeneficiary.as_view(action='register'))]
