from django.conf import settings
from academy_finance.models import USDWithdrawalPolicy
from .ledger import money, FinanceError

def validate(minimum, maximum, fee):
    values = tuple(money(v) for v in (minimum, maximum, fee))
    lo, hi, charge = values
    if not (0 < lo <= hi and 0 <= charge <= hi):
        raise FinanceError('Require positive minimum, maximum at least minimum, and nonnegative fee no greater than maximum.')
    return values

def current_policy():
    row = USDWithdrawalPolicy.objects.filter(pk=1).first()
    if row:
        return validate(row.minimum, row.maximum, row.fee)
    return validate(getattr(settings,'ACADEMY_USD_WITHDRAWAL_MINIMUM','1.00'), getattr(settings,'ACADEMY_USD_WITHDRAWAL_MAXIMUM','1000.00'), getattr(settings,'ACADEMY_USD_WITHDRAWAL_FEE','0.00'))

def serialize(values):
    return dict(zip(('minimum','maximum','fee'), map(str, values)))
