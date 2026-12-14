"""Provider transfer adapter. Ambiguous submissions remain reserved for verification."""
from urllib.parse import quote
from django.conf import settings
from django.db import transaction
from academy_finance.models import WithdrawalRequest
from .withdrawal_core import production_guard, require, authorize, reconcile_verified_transfer
from .referrals import require_director
from .paystack_bank_service import _call, PaystackOperationError
from .ledger import FinanceError
from .withdrawal_core import (
    MINIMUM_NGN_WITHDRAWAL,
    fail_undispatched_minimum,
)


def verify_transfer(*, director, withdrawal_id):
    production_guard()
    require_director(director)
    row = WithdrawalRequest.objects.select_related('wallet').get(pk=withdrawal_id)
    require(row.wallet.environment == 'LIVE' and row.wallet.currency == 'NGN', 'LIVE NGN required.')
    require(row.status in ('PROCESSING','SUCCESS','FAILED','REVERSED'), 'Transfer not dispatched.')
    data = _call('GET', '/transfer/verify/' + quote(row.provider_reference, safe=''), environment='LIVE')
    require(isinstance(data, dict) and data.get('domain') == 'live', 'Provider environment mismatch.')
    return reconcile_verified_transfer(withdrawal_id=row.pk, data=data)


def dispatch_transfer(*, director, withdrawal_id):
    production_guard()
    require_director(director)
    require(getattr(settings, 'ACADEMY_PAYSTACK_TRANSFERS_ENABLED', False) is True, 'Transfer dispatch not enabled.')
    # An institution-specific treasury guard must validate cash coverage, fees,
    # refund exposure and protected liabilities before any real transfer.
    from django.utils.module_loading import import_string
    guard_path = getattr(settings, 'ACADEMY_TRANSFER_TREASURY_GUARD', '')
    require(bool(guard_path), 'Treasury guard required.')
    guard = import_string(guard_path)
    with transaction.atomic():
        row = WithdrawalRequest.objects.select_for_update().get(pk=withdrawal_id)
        require(row.status == 'APPROVED', 'Only approved, undispatched requests may be submitted.')

        if row.amount < MINIMUM_NGN_WITHDRAWAL:
            return fail_undispatched_minimum(
                director=director,
                withdrawal_id=row.pk
            )
        from .financial_control import guard_dispatch
        guard_dispatch(row)
        require(row.wallet.environment == 'LIVE' and row.wallet.currency == 'NGN', 'LIVE NGN required.')
        authorize(row.requested_by, row.wallet)
        require(row.wallet.is_active and row.wallet.withdrawals_enabled, 'Wallet unavailable.')
        require(row.recipient.is_active and row.recipient.is_verified and row.recipient.wallet_id == row.wallet_id and row.recipient.recipient_code == row.recipient_snapshot.get('recipient_code'), 'Recipient changed.')
        require(row.provider_reference == 'fta-' + row.reference.hex, 'Invalid transfer reference.')
        require(guard(row) is True, 'Treasury clearance denied.')
        row.status = 'PROCESSING'
        row.save(update_fields=['status','updated_at'])
    # Never automatically resubmit after timeout or a process crash.
    # Verification by the same reference is the recovery path.
    try:
        _call('POST', '/transfer', environment='LIVE', payload={
            'source':'balance', 'amount':int(row.amount * 100),
            'recipient':row.recipient_snapshot['recipient_code'],
            'reference':row.provider_reference,
            'reason':'First Tech Academy withdrawal',
            'currency':'NGN'})
    except FinanceError as exc:
        reason = (
            f"Provider submission requires reconciliation: {exc}"
        )
        WithdrawalRequest.objects.filter(
            pk=row.pk,
            status='PROCESSING'
        ).update(failure_reason=reason)
        raise
    return verify_transfer(director=director, withdrawal_id=row.pk)
