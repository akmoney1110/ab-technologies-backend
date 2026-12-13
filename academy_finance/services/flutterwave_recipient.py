"""Cameroon beneficiary registration; provider registration is not ownership verification."""
import os
import re
import requests
from django.conf import settings
from django.db import transaction
from academy_finance.models import BankRecipient, FinanceWallet
from .withdrawal_core import production_guard, authorize, require
from .ledger import FinanceError
from .flutterwave_payout import banks, get


def register(*, user, wallet_id, bank_code, account_number, beneficiary_name):
    production_guard()
    wallet = FinanceWallet.objects.get(pk=wallet_id, currency='USD', environment='LIVE', kind='REFERRAL', is_active=True)
    authorize(user, wallet)
    require(isinstance(bank_code,str) and 0 < len(bank_code) <= 30, 'Invalid bank code.')
    require(isinstance(account_number,str) and re.fullmatch(r'(?:[0-9]{11}|[0-9]{16}|[0-9]{23})',account_number), 'Invalid Cameroon account number.')
    require(isinstance(beneficiary_name,str) and 2 <= len(beneficiary_name.strip()) <= 200, 'Invalid beneficiary name.')
    name = beneficiary_name.strip()
    matches = [b for b in banks('CM') if b['code'] == bank_code]
    require(len(matches)==1, 'Select a supported Cameroon bank.')
    bank = matches[0]['name']
    require(len(bank)<=150 and (len(account_number)==23 or 'ecobank' in bank.casefold()), 'Bank requires a 23-digit IBAN.')
    key = getattr(settings,'ACADEMY_FLUTTERWAVE_PAYOUT_SECRET_KEY','') or os.getenv('FLUTTERWAVE_LIVE_SECRET_KEY') or os.getenv('FLUTTERWAVE_SECRET_KEY','')
    require(bool(key) and 'TEST' not in key.upper(), 'Configure live Flutterwave credentials.')
    try:
        response = requests.post('https://api.flutterwave.com/v3/beneficiaries',json={'account_bank':bank_code,'account_number':account_number,'beneficiary_name':name,'currency':'XAF','bank_name':bank},headers={'Authorization':'Bearer '+key,'Accept':'application/json'},timeout=(5,20),allow_redirects=False)
        response.raise_for_status()
        body=response.json()
    except (requests.RequestException,ValueError):
        raise FinanceError('Beneficiary registration uncertain or rejected; check provider before retrying.') from None
    require(isinstance(body,dict) and body.get('status')=='success' and isinstance(body.get('data'),dict), 'Provider did not confirm registration.')
    code=str(body['data'].get('id',''))
    require(code.isascii() and code.isdigit() and 0<int(code)<=2147483647,'Invalid provider beneficiary ID.')
    evidence=get('/beneficiaries/'+code)
    require(isinstance(evidence,dict) and str(evidence.get('id'))==code and str(evidence.get('account_number'))==account_number and str(evidence.get('bank_code'))==bank_code and str(evidence.get('full_name','')).strip().casefold()==name.casefold(),'Provider beneficiary details mismatch.')
    with transaction.atomic():
        wallet=FinanceWallet.objects.select_for_update().get(pk=wallet_id)
        authorize(user,wallet)
        require(wallet.is_active and wallet.currency=='USD' and wallet.environment=='LIVE' and wallet.kind=='REFERRAL','Wallet unavailable.')
        require(not BankRecipient.objects.filter(provider='FLUTTERWAVE',recipient_code=code).exclude(wallet=wallet).exists(),'Beneficiary already linked elsewhere.')
        row,created=BankRecipient.objects.get_or_create(wallet=wallet,provider='FLUTTERWAVE',recipient_code=code,defaults={'bank_name':bank,'bank_code':bank_code,'account_name':name,'account_last_four':account_number[-4:],'is_verified':False,'is_active':True})
        return row,created
