from collections.abc import Mapping
from django.urls import path
from rest_framework.response import Response
from rest_framework.exceptions import NotFound, ValidationError
from .models import FinanceWallet, BankRecipient, WithdrawalRequest
from .withdrawal_api import FinanceEndpoint, recipient_data, withdrawal_data
from .services.withdrawal_core import authorize, production_guard, cancel_request
from .services.usd_withdrawal import request_usd, approve_usd
from .services.ledger import FinanceError

class USDWithdrawal(FinanceEndpoint):
    def wallet(self, request, wallet_id):
        try:
            wallet = FinanceWallet.objects.get(pk=wallet_id, environment='LIVE', currency='USD', kind='REFERRAL', is_active=True)
            authorize(request.user, wallet)
            return wallet
        except (FinanceWallet.DoesNotExist, FinanceError):
            raise NotFound('Wallet unavailable.')

    def get(self, request, wallet_id, withdrawal_id=None):
        wallet = self.wallet(request, wallet_id)
        if self.action == 'recipients':
            return Response([recipient_data(r) for r in BankRecipient.objects.filter(wallet=wallet, provider='FLUTTERWAVE', is_active=True, is_verified=True).order_by('-pk')[:100]])
        if self.action == 'history':
            return Response([withdrawal_data(r) for r in WithdrawalRequest.objects.filter(wallet=wallet).order_by('-pk')[:100]])
        raise NotFound()

    def post(self, request, wallet_id=None, withdrawal_id=None):
        if not isinstance(request.data, Mapping):
            raise ValidationError('Invalid request body.')
        try:
            production_guard()
            if self.action == 'approve':
                from .services.referrals import require_director
                require_director(request.user)
                self.pin(request)
                return Response(withdrawal_data(approve_usd(director=request.user, withdrawal_id=withdrawal_id)))
            wallet = self.wallet(request, wallet_id)
            self.pin(request)
            if self.action == 'request':
                rid = request.data.get('recipient_id')
                if type(rid) is not int:
                    raise ValidationError('Invalid beneficiary.')
                row, created = request_usd(user=request.user, wallet_id=wallet.pk, recipient_id=rid, amount=request.data.get('amount'), request_id=request.data.get('request_id'))
                return Response(withdrawal_data(row), status=201 if created else 200)
            if self.action == 'cancel':
                if not WithdrawalRequest.objects.filter(pk=withdrawal_id, wallet=wallet).exists():
                    raise NotFound()
                return Response(withdrawal_data(cancel_request(user=request.user, withdrawal_id=withdrawal_id)))
        except FinanceError as exc:
            raise ValidationError(str(exc))
        except (BankRecipient.DoesNotExist, WithdrawalRequest.DoesNotExist, FinanceWallet.DoesNotExist):
            raise NotFound()
        raise NotFound()

urlpatterns = [path('usd/wallets/<int:wallet_id>/'+route, USDWithdrawal.as_view(action=action)) for route, action in [('recipients/','recipients'),('withdrawals/','history'),('withdrawals/request/','request'),('withdrawals/<int:withdrawal_id>/cancel/','cancel')]]
urlpatterns += [path('usd/withdrawals/<int:withdrawal_id>/approve/', USDWithdrawal.as_view(action='approve'))]
