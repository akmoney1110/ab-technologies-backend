"""NGN bank discovery and verified recipient registration. No transfer dispatch."""
import os
import re
import requests
from django.db import transaction
from django.utils import timezone
from academy_finance.models import FinanceWallet, BankRecipient, WithdrawalRequest
from .ledger import FinanceError
from .withdrawal_core import authorize, production_guard


class PaystackOperationError(FinanceError):
    def __init__(self, http_status, provider_message):
        self.http_status = http_status
        self.provider_message = provider_message
        super().__init__(
            f"Paystack rejected bank operation (HTTP {http_status})."
        )


def _call(method, path, *, environment, params=None, payload=None):
    if environment not in ('TEST', 'LIVE'):
        raise FinanceError('Invalid environment.')
    key = os.environ.get(f'PAYSTACK_{environment}_SECRET_KEY') or os.environ.get('PAYSTACK_SECRET_KEY', '')
    if not key.startswith('sk_live_' if environment == 'LIVE' else 'sk_test_'):
        raise FinanceError('Matching Paystack secret key required.')
    try:
        response = requests.request(method, 'https://api.paystack.co' + path,
            headers={'Authorization': 'Bearer ' + key}, params=params, json=payload,
            timeout=(5, 20), allow_redirects=False)
        result = response.json()
    except (requests.RequestException, ValueError):
        raise FinanceError('Paystack response unavailable; retry later.') from None
    if not response.ok or not isinstance(result, dict) or result.get('status') is not True:
        message = result.get("message", "") if isinstance(result, dict) else ""
        raise PaystackOperationError(
            response.status_code,
            str(message)[:500]
        )
    return result.get('data')


def list_banks(*, environment='TEST'):
    data = _call('GET', '/bank', environment=environment,
                 params={'country':'nigeria', 'currency':'NGN', 'perPage':100, 'use_cursor':'false'})
    if not isinstance(data, list):
        raise FinanceError('Invalid bank list.')
    return [{'name': b['name'], 'code': b['code']} for b in data
            if isinstance(b, dict) and b.get('active') is True and b.get('name') and b.get('code')]


def resolve_account(*, account_number, bank_code, environment='TEST'):
    if not isinstance(account_number, str) or not re.fullmatch(r'[0-9]{10}', account_number):
        raise FinanceError('A ten-digit Nigerian account number is required.')
    if not isinstance(bank_code, str) or not re.fullmatch(r'[0-9]{1,30}', bank_code):
        raise FinanceError('Invalid bank code.')
    data = _call('GET', '/bank/resolve', environment=environment,
                 params={'account_number':account_number, 'bank_code':bank_code})
    if not isinstance(data, dict) or data.get('account_number') != account_number or not isinstance(data.get('account_name'), str) or not data['account_name'].strip():
        raise FinanceError('Account verification mismatch.')
    return data['account_name'].strip()


def register_recipient(*, user, wallet_id, account_number, bank_code):
    wallet = FinanceWallet.objects.get(pk=wallet_id)
    authorize(user, wallet)
    if not wallet.is_active or wallet.currency != 'NGN':
        raise FinanceError('Active NGN wallet required.')
    env = wallet.environment
    if env == 'LIVE':
        production_guard()
    name = resolve_account(account_number=account_number, bank_code=bank_code, environment=env)
    data = _call('POST', '/transferrecipient', environment=env, payload={
        'type':'nuban', 'name':name, 'account_number':account_number,
        'bank_code':bank_code, 'currency':'NGN'})
    if not isinstance(data, dict):
        raise FinanceError('Invalid recipient response.')
    details = data.get('details') or {}
    code = data.get('recipient_code')
    bank_name = details.get('bank_name')
    if (data.get('active') is not True or data.get('currency') != 'NGN' or data.get('domain') != env.lower()
        or details.get('account_number') != account_number or details.get('bank_code') != bank_code
        or not isinstance(code, str) or not code.startswith('RCP_') or len(code)>150
        or not isinstance(bank_name, str) or not bank_name or len(bank_name)>150 or len(name)>200):
        raise FinanceError('Recipient verification mismatch.')
    with transaction.atomic():
        locked = FinanceWallet.objects.select_for_update().get(pk=wallet_id)
        authorize(user, locked)
        if not locked.is_active or locked.environment != env or locked.currency != 'NGN':
            raise FinanceError('Wallet changed during verification.')
        existing = BankRecipient.objects.filter(wallet=locked, provider='PAYSTACK', recipient_code=code).first()
        if existing:
            if not existing.is_verified or existing.bank_code != bank_code or existing.account_last_four != account_number[-4:]:
                raise FinanceError('Existing recipient requires review.')

            if not existing.is_active:
                existing.is_active = True
                existing.verified_at = timezone.now()
                existing.save(update_fields=['is_active', 'verified_at'])

            return existing, False
        return BankRecipient.objects.create(wallet=locked, bank_name=bank_name, bank_code=bank_code,
            account_name=name, account_last_four=account_number[-4:], provider='PAYSTACK',
            recipient_code=code, is_verified=True, is_active=True, verified_at=timezone.now()), True


@transaction.atomic
def deactivate_recipient(*, user, wallet_id, recipient_id):
    """Deactivate a saved account without deleting financial history."""

    production_guard()

    wallet = FinanceWallet.objects.select_for_update().get(pk=wallet_id)
    authorize(user, wallet)

    if (
        wallet.environment != 'LIVE'
        or wallet.currency != 'NGN'
        or not wallet.is_active
        or wallet.kind not in ('TEACHER', 'REFERRAL')
    ):
        raise FinanceError('Wallet unavailable.')

    recipient = BankRecipient.objects.select_for_update().get(
        pk=recipient_id,
        wallet=wallet,
        provider='PAYSTACK'
    )

    if WithdrawalRequest.objects.filter(
        wallet=wallet,
        recipient=recipient,
        status__in=['REQUESTED', 'APPROVED', 'PROCESSING']
    ).exists():
        raise FinanceError(
            'This bank account has an outstanding withdrawal. '
            'Wait until the withdrawal is completed or cancelled.'
        )

    if recipient.is_active:
        recipient.is_active = False
        recipient.save(update_fields=['is_active'])

    return recipient
