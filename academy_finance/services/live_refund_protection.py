"""LIVE withdrawal gate: recheck allocated receipts before dispatch.
No automatic debits or write-offs; unresolved exposure blocks dispatch.
"""
from django.db import connection
from academy_finance.models import RevenueAllocation
from .withdrawal_core import production_guard, require
from .ledger import FinanceError
from .payment_clearance import authorize_earning_release
from .treasury import authorize_transfer


def scan_live_allocations():
    production_guard()
    rows = RevenueAllocation.objects.filter(environment='LIVE', currency='NGN').order_by('pk')
    checked = 0
    for allocation in rows.iterator(chunk_size=100):
        try:
            require(authorize_earning_release(allocation) is True, 'Clearance denied.')
        except Exception as exc:
            raise FinanceError(f'LIVE allocation {allocation.pk} requires refund/dispute review ({type(exc).__name__}).') from exc
        checked += 1
    return checked


def authorize_protected_transfer(row):
    production_guard()
    require(connection.in_atomic_block, 'Atomic dispatch required.')
    with connection.cursor() as cursor:
        cursor.execute('SELECT pg_advisory_xact_lock(%s)', [467210932])
    scan_live_allocations()
    from academy_finance.models import LedgerEntry
    if LedgerEntry.objects.filter(event_key__startswith="internal-fx:", wallet__currency="NGN", wallet__environment="LIVE").exists():
        from .usd_clearance import scan_usd
        scan_usd()
    return authorize_transfer(row)
