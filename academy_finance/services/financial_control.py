from academy_finance.models import FinancialRestriction, FinancialWithdrawalHold, FinanceWallet
from .ledger import FinanceError, ZERO

def restriction(wallet):
    from django.utils import timezone
    from django.db.models import Q
    return FinancialRestriction.objects.filter(wallet=wallet).filter(Q(expires_at__isnull=True)|Q(expires_at__gt=timezone.now())).first()

def guard_dispatch(row):
    # Caller holds withdrawal row lock; serialize with wallet restriction updates.
    wallet = FinanceWallet.objects.select_for_update().get(pk=row.wallet_id)
    r = restriction(wallet)
    if r and r.block_withdrawals:
        raise FinanceError('Wallet withdrawals are suspended.')
    if FinancialWithdrawalHold.objects.filter(withdrawal=row, active=True).exists():
        raise FinanceError('Withdrawal is on financial hold.')


def earning_state(wallet, key):
    from academy_finance.models import FinancialControlEvent
    from decimal import Decimal
    held=False; reversed_amount=ZERO
    for e in FinancialControlEvent.objects.filter(wallet=wallet, evidence__earning_key=key).order_by('pk'):
        if e.action=='HOLD_EARNING': held=True
        elif e.action=='RELEASE_EARNING': held=False
        elif e.action=='REVERSE_EARNING': reversed_amount+=Decimal(e.evidence['amount'])
        elif e.action=='RESTORE_EARNING': reversed_amount-=Decimal(e.evidence['amount'])
    return held,reversed_amount

def guard_earning_release(wallet,event_key):
    if event_key.endswith(':release') and event_key.startswith(('earning:','term:')):
        held,reversed_amount=earning_state(wallet,event_key.rsplit(':',1)[0])
        if held or reversed_amount:
            raise FinanceError('Individual earning held or adjusted; restore outstanding reversal before normal release.')
