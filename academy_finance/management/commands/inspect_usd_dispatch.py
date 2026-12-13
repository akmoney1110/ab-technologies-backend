from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from academy_finance.models import WithdrawalRequest
from academy_finance.services.withdrawal_core import production_guard, authorize, require
from academy_finance.services.financial_control import guard_dispatch
from academy_finance.services.flutterwave_payout import get, quote_transfer
from academy_finance.services.ledger import FinanceError
from decimal import Decimal

class Command(BaseCommand):
    help = 'Read-only preflight for an approved Cameroon withdrawal; never submits money.'
    def add_arguments(self, parser):
        parser.add_argument('withdrawal_id', type=int)
        parser.add_argument('destination_amount', type=int)
    def handle(self, *args, **opts):
        try:
            production_guard()
            with transaction.atomic():
                row = WithdrawalRequest.objects.select_for_update().get(pk=opts['withdrawal_id'])
                require(row.wallet.currency == 'USD' and row.wallet.environment == 'LIVE' and row.wallet.kind == 'REFERRAL', 'Not a live partner USD withdrawal.')
                require(row.status == 'APPROVED' and row.approved_by_id is not None, 'Director approval required.')
                guard_dispatch(row)
                authorize(row.requested_by, row.wallet)
                r = row.recipient
                require(r.wallet_id == row.wallet_id and r.provider == 'FLUTTERWAVE' and r.is_active and r.is_verified and r.recipient_code == row.recipient_snapshot.get('recipient_code'), 'Verified unchanged beneficiary required.')
                require(r.recipient_code.isascii() and r.recipient_code.isdigit(), 'Invalid beneficiary identifier.')
                data = get('/beneficiaries/'+r.recipient_code)
                require(isinstance(data,dict) and str(data.get('id')) == r.recipient_code and str(data.get('bank_code')) == r.bank_code and str(data.get('account_number','')).endswith(r.account_last_four) and str(data.get('full_name','')).strip().casefold() == r.account_name.strip().casefold(), 'Beneficiary evidence mismatch.')
                require(data.get('currency') == 'XAF', 'Provider has not confirmed XAF beneficiary currency.')
                quote = quote_transfer('USD','XAF',opts['destination_amount'])
                require(Decimal(quote['source_amount']) == row.amount, 'Quoted principal differs from reserved USD amount.')
                self.stdout.write('Principal and beneficiary preflight passed. Fees, treasury and executable rate lock NOT verified. No transfer submitted.')
        except (FinanceError, WithdrawalRequest.DoesNotExist) as exc:
            raise CommandError(str(exc)) from None
