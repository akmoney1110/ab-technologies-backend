"""Internal USD reservation only. No provider calls or client-supplied verification."""
from uuid import UUID
from django.db import transaction
from django.conf import settings
from django.utils import timezone
from academy_finance.models import FinanceWallet, BankRecipient, WithdrawalRequest
from .withdrawal_core import production_guard, authorize, require, movement
from .ledger import positive_money, money, wallet_summary, reserve_withdrawal
from .financial_control import guard_dispatch
from .referrals import require_director

@transaction.atomic
def request_usd(*, user, wallet_id, recipient_id, amount, request_id):
    production_guard()
    wallet = FinanceWallet.objects.select_for_update().get(pk=wallet_id)
    authorize(user, wallet)
    require(wallet.kind == 'REFERRAL' and wallet.currency == 'USD' and wallet.environment == 'LIVE', 'LIVE partner USD wallet required.')
    amount = positive_money(amount)
    try:
        reference = UUID(str(request_id))
    except (ValueError, TypeError, AttributeError):
        require(False, 'Valid request UUID required.')
    existing = WithdrawalRequest.objects.filter(reference=reference).first()
    if existing:
        require(existing.wallet_id == wallet.pk and existing.requested_by_id == user.pk and existing.recipient_id == recipient_id and existing.amount == amount, 'Conflicting withdrawal request.')
        return existing, False
    require(wallet.is_active and wallet.withdrawals_enabled, 'Wallet withdrawals unavailable.')
    from .usd_policy import current_policy
    minimum, maximum, fee = current_policy()
    require(minimum <= amount <= maximum and fee >= 0, 'USD withdrawal outside configured limits.')
    require(amount + fee <= money(wallet_summary(wallet)['withdrawable']), 'Insufficient unrestricted USD earnings.')
    recipient = BankRecipient.objects.select_for_update().get(pk=recipient_id, wallet=wallet)
    require(recipient.provider == 'FLUTTERWAVE' and recipient.is_active and recipient.is_verified and bool(recipient.recipient_code), 'Verified Flutterwave beneficiary required.')
    row = WithdrawalRequest.objects.create(reference=reference, wallet=wallet, recipient=recipient, requested_by=user, amount=amount, transfer_fee=fee, status='REQUESTED', provider_reference='fta-usd-'+reference.hex, recipient_snapshot={'provider':'FLUTTERWAVE','currency':'USD','recipient_code':recipient.recipient_code,'account_name':recipient.account_name,'account_last_four':recipient.account_last_four,'bank_code':recipient.bank_code})
    guard_dispatch(row)
    movement(row, 'reserve', reserve_withdrawal)
    return row, True

@transaction.atomic
def approve_usd(*, director, withdrawal_id):
    production_guard()
    require_director(director)
    row = WithdrawalRequest.objects.select_for_update().get(pk=withdrawal_id)
    require(row.wallet.kind == 'REFERRAL' and row.wallet.currency == 'USD' and row.wallet.environment == 'LIVE', 'LIVE partner USD withdrawal required.')
    if row.status == 'APPROVED':
        return row
    require(row.status == 'REQUESTED', 'Withdrawal must be requested.')
    guard_dispatch(row)
    row.wallet.refresh_from_db()
    authorize(row.requested_by, row.wallet)
    require(row.wallet.is_active and row.wallet.withdrawals_enabled, 'Wallet unavailable.')
    recipient = BankRecipient.objects.select_for_update().get(pk=row.recipient_id)
    require(recipient.wallet_id == row.wallet_id and recipient.provider == 'FLUTTERWAVE' and recipient.is_active and recipient.is_verified and recipient.recipient_code == row.recipient_snapshot.get('recipient_code'), 'Beneficiary changed or unavailable.')
    row.status = 'APPROVED'
    row.approved_by = director
    row.approved_at = timezone.now()
    row.save(update_fields=['status','approved_by','approved_at','updated_at'])
    return row
