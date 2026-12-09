"""Conservative LIVE NGN treasury gate; requires explicit operational clearance."""
from decimal import Decimal
from django.conf import settings
from django.db import connection
from django.db.models import Sum
from academy_finance.models import LedgerEntry, WithdrawalRequest, AcademicTermEntitlement, PaymentFinancialEvidence, RevenueAllocation
from .ledger import FinanceError, money, wallet_balances
from .paystack_bank_service import _call
from .withdrawal_core import production_guard, require

ZERO = Decimal('0.00')

def total(qs, field):
    return qs.aggregate(value=Sum(field))['value'] or ZERO

def provider_balance():
    data = _call('GET', '/balance', environment='LIVE')
    require(isinstance(data, list), 'Invalid provider balance response.')
    rows = [r for r in data if isinstance(r, dict) and r.get('currency') == 'NGN']
    require(len(rows) == 1 and type(rows[0].get('balance')) is int and rows[0]['balance'] >= 0, 'Unverified NGN provider balance.')
    return money(Decimal(rows[0]['balance']) / 100)

def treasury_report():
    production_guard()
    ledger = LedgerEntry.objects.filter(wallet__environment='LIVE', wallet__currency='NGN')
    buckets = {b: total(ledger.filter(bucket=b), 'amount') for b in ('PENDING','AVAILABLE','RESERVED')}
    require(all(v >= ZERO for v in buckets.values()), 'Negative treasury bucket.')
    vacant = total(AcademicTermEntitlement.objects.filter(environment='LIVE', currency='NGN', status='AWAITING_APPOINTMENT'), 'amount')
    evidence = PaymentFinancialEvidence.objects.filter(environment='LIVE', currency='NGN')
    # Unallocated receipts are protected at gross value, including historical receipts.
    allocated_refs = RevenueAllocation.objects.filter(environment='LIVE', currency='NGN').values('provider_reference')
    unallocated = total(evidence.exclude(provider_reference__in=allocated_refs), 'gross_amount')
    processing = WithdrawalRequest.objects.filter(wallet__environment='LIVE', wallet__currency='NGN', status='PROCESSING').count()
    cash = provider_balance()
    return dict(provider_balance=cash, **buckets, vacant=vacant, unallocated=unallocated,
                protected=sum(buckets.values(), ZERO)+vacant+unallocated, processing=processing)

def authorize_transfer(row):
    production_guard()
    require(connection.in_atomic_block, 'Treasury gate requires atomic dispatch.')
    # All dispatchers must use this same transaction-scoped lock. Only one unresolved transfer at a time.
    with connection.cursor() as cursor:
        cursor.execute('SELECT pg_advisory_xact_lock(%s)', [467210932])
    require(getattr(settings, 'ACADEMY_TREASURY_CLEARANCE', False) is True, 'Treasury operational clearance required.')
    require(row.status == 'APPROVED' and row.wallet.environment == 'LIVE' and row.wallet.currency == 'NGN', 'Approved LIVE NGN request required.')
    require(wallet_balances(row.wallet)['RESERVED'] >= row.amount + row.transfer_fee, 'Withdrawal reservation missing.')
    report = treasury_report()
    require(report['processing'] == 0, 'An unresolved transfer must be reconciled first.')
    fee = money(getattr(settings, 'ACADEMY_TREASURY_TRANSFER_FEE_BUFFER', '0'))
    reserve = money(getattr(settings, 'ACADEMY_TREASURY_REFUND_RESERVE', '0'))
    require(fee > ZERO and reserve > ZERO, 'Explicit positive fee and refund reserves required.')
    require(report['provider_balance'] >= report['protected'] + fee + reserve, 'Insufficient cash coverage for protected obligations.')
    return True
