"""Authenticated LIVE NGN withdrawal endpoints. Dispatch remains worker-only."""
import re
from datetime import timedelta
from django.contrib.auth.hashers import check_password
from django.db import transaction
from django.conf import settings
from collections.abc import Mapping
from django.utils import timezone
from django.urls import path
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.exceptions import PermissionDenied, ValidationError, NotFound
from rest_framework.throttling import UserRateThrottle
from authentication.academy_authentication import AcademyJWTAuthentication
from authentication.academy_security_models import AcademySecurity
from .models import FinanceWallet, BankRecipient, WithdrawalRequest
from .services.ledger import FinanceError
from .services.withdrawal_core import authorize, production_guard, request_withdrawal, cancel_request, approve_request
from .services.paystack_bank_service import list_banks, resolve_account, register_recipient, deactivate_recipient

class FinanceThrottle(UserRateThrottle):
    scope = 'live_finance'
    rate = '30/min'

@transaction.atomic
def verify_pin(user, pin):
    sec = AcademySecurity.objects.select_for_update().filter(user=user).first()
    now = timezone.now()
    if not sec or not sec.pin_hash or (sec.locked_until and sec.locked_until > now):
        return False
    if not isinstance(pin, str) or not re.fullmatch(r'[0-9]{6}', pin):
        return False
    ok = check_password(pin, sec.pin_hash)
    if ok:
        sec.failures = 0
        sec.locked_until = None
    else:
        sec.failures += 1
        if sec.failures >= 5:
            sec.failures = 0
            sec.locked_until = now + timedelta(minutes=30)
    sec.save(update_fields=['failures','locked_until'])
    return ok

def recipient_data(row):
    return dict(id=row.pk, bank_name=row.bank_name, bank_code=row.bank_code, account_name=row.account_name, account_last_four=row.account_last_four)

def withdrawal_data(row):
    return dict(id=row.pk, reference=str(row.reference), amount=str(row.amount), transfer_fee=str(row.transfer_fee), status=row.status, created_at=row.created_at.isoformat())

class FinanceEndpoint(APIView):
    authentication_classes = [AcademyJWTAuthentication]
    permission_classes = [IsAuthenticated]
    throttle_classes = [FinanceThrottle]
    action = None

    def wallet(self, request, wallet_id):
        try:
            wallet = FinanceWallet.objects.get(pk=wallet_id, environment='LIVE', currency='NGN', is_active=True)
            authorize(request.user, wallet)
        except (FinanceWallet.DoesNotExist, FinanceError):
            raise NotFound('Wallet unavailable.')
        return wallet

    def pin(self, request):
        if not verify_pin(request.user, request.data.get('pin')):
            raise PermissionDenied('PIN invalid, locked or not configured.')

    def get(self, request, wallet_id, withdrawal_id=None):
        wallet = self.wallet(request, wallet_id)
        try:
            if self.action == 'banks':
                production_guard()
                return Response(list_banks(environment='LIVE'))
            if self.action == 'recipients':
                return Response([recipient_data(r) for r in BankRecipient.objects.filter(wallet=wallet,is_active=True,is_verified=True).order_by('-pk')[:100]])
            if self.action == 'history':
                return Response([withdrawal_data(r) for r in WithdrawalRequest.objects.filter(wallet=wallet).order_by('-pk')[:100]])
        except FinanceError as exc:
            raise ValidationError(str(exc))
        raise NotFound()

    def post(self, request, wallet_id, withdrawal_id=None):
        wallet = self.wallet(request, wallet_id)
        try:
            production_guard()
            data = request.data
            if not isinstance(data, Mapping):
                raise ValidationError("Invalid request body.")
            self.pin(request)
            if self.action == 'resolve':
                return Response({'account_name':resolve_account(account_number=data.get('account_number'),bank_code=data.get('bank_code'),environment='LIVE')})
            if self.action == 'recipients':
                row, created = register_recipient(user=request.user,wallet_id=wallet.pk,account_number=data.get('account_number'),bank_code=data.get('bank_code'))
                return Response(recipient_data(row),status=201 if created else 200)
            if self.action == 'remove_recipient':
                rid = data.get('recipient_id')

                if type(rid) is not int or rid <= 0:
                    raise ValidationError('Invalid recipient.')

                deactivate_recipient(
                    user=request.user,
                    wallet_id=wallet.pk,
                    recipient_id=rid
                )

                return Response({
                    'removed': True,
                    'recipient_id': rid
                })

            if self.action == 'request':
                rid = data.get('recipient_id')
                if type(rid) is not int or not BankRecipient.objects.filter(pk=rid,wallet=wallet,is_active=True,is_verified=True).exists():
                    raise ValidationError('Invalid recipient.')
                row, created = request_withdrawal(user=request.user,wallet_id=wallet.pk,recipient_id=rid,amount=data.get('amount'),request_id=data.get('request_id'))
                return Response(withdrawal_data(row),status=201 if created else 200)
            if self.action == 'cancel':
                if not WithdrawalRequest.objects.filter(pk=withdrawal_id,wallet=wallet).exists():
                    raise NotFound()
                return Response(withdrawal_data(cancel_request(user=request.user,withdrawal_id=withdrawal_id)))
        except FinanceError as exc:
            raise ValidationError(str(exc))
        except (BankRecipient.DoesNotExist, WithdrawalRequest.DoesNotExist):
            raise NotFound()
        raise NotFound()

class DirectorApproval(APIView):
    authentication_classes = [AcademyJWTAuthentication]
    permission_classes = [IsAuthenticated]
    throttle_classes = [FinanceThrottle]
    def post(self, request, withdrawal_id):
        if getattr(settings, "ACADEMY_AUTO_WITHDRAWAL_APPROVAL", False):
            raise PermissionDenied("Individual approval is disabled under automatic payouts.")
        if not request.user.is_active or not request.user.is_superuser:
            raise PermissionDenied()
        if not verify_pin(request.user,request.data.get('pin')):
            raise PermissionDenied('PIN invalid, locked or not configured.')
        try:
            return Response(withdrawal_data(approve_request(director=request.user,withdrawal_id=withdrawal_id)))
        except FinanceError as exc:
            raise ValidationError(str(exc))
        except WithdrawalRequest.DoesNotExist:
            raise NotFound()

urlpatterns = [path('wallets/<int:wallet_id>/'+route,FinanceEndpoint.as_view(action=action)) for route,action in [('banks/','banks'),('resolve/','resolve'),('recipients/','recipients'),('recipients/remove/','remove_recipient'),('withdrawals/','history'),('withdrawals/request/','request'),('withdrawals/<int:withdrawal_id>/cancel/','cancel')]]
urlpatterns += [path('withdrawals/<int:withdrawal_id>/approve/',DirectorApproval.as_view())]
