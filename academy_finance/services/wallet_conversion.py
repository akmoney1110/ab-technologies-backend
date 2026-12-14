"""Treasury-backed internal USD to NGN conversion, no external FX trade."""
from decimal import Decimal, ROUND_DOWN, InvalidOperation
from uuid import UUID
from django.conf import settings
from django.core import signing
from django.db import transaction, connection
from academy_finance.models import FinanceWallet, LedgerEntry
from .ledger import positive_money, money, wallet_summary, _post_entries, FinanceError
from .withdrawal_core import authorize, require, production_guard
from .financial_control import restriction
from .treasury import treasury_report

SALT = 'fta-usd-ngn-conversion-v1'

def rate():
    require(
        getattr(settings, 'ACADEMY_INTERNAL_FX_ENABLED', False) is True,
        'Conversion is not available.'
    )
    from .automatic_exchange_rate import get_exchange_rate
    return Decimal(get_exchange_rate()['rate'])


def source(user, wallet_id):
    wallet = FinanceWallet.objects.get(pk=wallet_id, currency='USD', environment='LIVE', kind__in=('REFERRAL','TEACHER','ACADEMY'), is_active=True)
    authorize(user, wallet)
    return wallet


def destination(wallet, *, lock=False):
    """Conversion requires an existing eligible NGN wallet."""
    from .dashboard import referral_ngn_visible

    wallets = FinanceWallet.objects.filter(
        owner=wallet.owner,
        kind=wallet.kind,
        currency="NGN",
        environment="LIVE",
    )

    if lock:
        wallets = wallets.select_for_update()

    target = wallets.first()

    require(
        target is not None,
        "Currency conversion requires an existing NGN wallet."
    )

    if wallet.kind == "REFERRAL":
        require(
            referral_ngn_visible(target),
            "Your NGN wallet is not yet available."
        )

    require(
        target.is_active
        and target.withdrawals_enabled
        and not restriction(target),
        "NGN wallet unavailable or restricted."
    )

    return target


def quote(user, wallet_id, amount):
    wallet = source(user, wallet_id)
    destination(wallet)
    amount = positive_money(amount)
    require(
        getattr(settings, 'ACADEMY_INTERNAL_FX_ENABLED', False) is True,
        'Conversion is not available.'
    )
    from .automatic_exchange_rate import get_exchange_rate
    snapshot = get_exchange_rate()
    r = Decimal(snapshot['rate'])
    target = money((amount*r).quantize(Decimal('.01'), rounding=ROUND_DOWN))
    require(target > 0, 'Conversion amount is too small.')
    data = dict(
        user=user.pk,
        wallet=wallet.pk,
        usd=str(amount),
        ngn=str(target),
        rate=str(r),
        rate_source=snapshot['source'],
        rate_updated_at=snapshot['updated_at'],
    )
    return dict(**data, token=signing.dumps(data, salt=SALT), expires_in=120)

@transaction.atomic
def convert(user, wallet_id, token, request_id):
    production_guard()
    try:
        ref = str(UUID(str(request_id)))
        data = signing.loads(token, salt=SALT)  # expiry checked after idempotent lookup
    except (ValueError, TypeError, signing.BadSignature):
        raise FinanceError('Invalid conversion request.')
    require(data['user']==user.pk and data['wallet']==wallet_id, 'Quote ownership mismatch.')
    with connection.cursor() as cursor:
        cursor.execute('SELECT pg_advisory_xact_lock(%s)', [467210932])
    wallet = source(user, wallet_id)
    wallet = FinanceWallet.objects.select_for_update().get(pk=wallet.pk)
    key = 'internal-fx:'+ref
    existing = LedgerEntry.objects.filter(event_key=key+':usd:0').first()
    if existing:
        require(existing.wallet_id==wallet.pk and existing.metadata==data, 'Conflicting conversion request.')
        require(LedgerEntry.objects.filter(event_key=key+':ngn:0', metadata=data).exists(), 'Incomplete conversion record.')
        return dict(data, reference=ref, status='COMPLETED')
    try:
        signing.loads(token, salt=SALT, max_age=120)
    except signing.BadSignature:
        raise FinanceError('Quote expired. Request a new quote.')
    require(Decimal(data['rate'])==rate(), 'Rate changed. Request a new quote.')
    usd, ngn = positive_money(data['usd']), positive_money(data['ngn'])
    require(amount_ok(wallet, usd), 'Insufficient unrestricted USD funds.')
    target = destination(wallet, lock=True)
    require(getattr(settings, 'ACADEMY_TREASURY_CLEARANCE', False) is True, 'Treasury clearance required.')
    from .usd_clearance import scan_usd
    scan_usd()
    report = treasury_report()
    fee = positive_money(getattr(settings, 'ACADEMY_TREASURY_TRANSFER_FEE_BUFFER', '0'))
    reserve = positive_money(getattr(settings, 'ACADEMY_TREASURY_REFUND_RESERVE', '0'))
    require(report['processing']==0 and report['provider_balance'] >= report['protected']+ngn+fee+reserve, 'Insufficient cleared NGN treasury coverage.')
    for w, suffix, amount in ((wallet,'usd',-usd),(target,'ngn',ngn)):
        _post_entries(wallet_id=w.pk,event_key=key+':'+suffix,source_reference=ref,description='Internal USD to NGN conversion',entries=[('AVAILABLE',amount)],metadata=data)
    return dict(data, reference=ref, status='COMPLETED')

def amount_ok(wallet, amount):
    return wallet.is_active and not restriction(wallet) and amount <= money(wallet_summary(wallet)['withdrawable'])
