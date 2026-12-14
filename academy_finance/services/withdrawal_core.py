"""Shared LIVE withdrawal reservation and reconciliation; provider dispatch is separate."""
from uuid import UUID
from django.conf import settings
from django.db import transaction, connection
from django.utils import timezone
from academy_finance.models import FinanceWallet, BankRecipient, WithdrawalRequest, ReferralPartner
from .ledger import (FinanceError, positive_money, money, reserve_withdrawal,
                     complete_withdrawal, restore_failed_withdrawal, restore_reversed_withdrawal)
from .referrals import require_active_user, require_director


MINIMUM_NGN_WITHDRAWAL = money("50.00")


def validate_withdrawal_amount(value):
    amount = positive_money(value)
    require(
        amount >= MINIMUM_NGN_WITHDRAWAL,
        "Minimum withdrawal amount is NGN 50.00."
    )
    return amount


def require(condition, message):
    if not condition:
        raise FinanceError(message)


def production_guard():
    require(connection.vendor == 'postgresql' and not settings.DEBUG,
            'LIVE withdrawals require PostgreSQL and DEBUG=False.')


def authorize(user, wallet):
    require_active_user(user)
    require(user.is_email_verified, 'Verified email required.')
    if wallet.kind == 'ACADEMY':
        require_director(user)
    else:
        require(wallet.owner_id == user.pk, 'Wallet ownership required.')
        if wallet.kind == 'TEACHER':
            require(user.role == 'TEACHER', 'Teacher account required.')
        elif wallet.kind == 'REFERRAL':
            require(ReferralPartner.objects.filter(user=user, status='ACTIVE').exists(), 'Active referral partnership required.')
        else:
            raise FinanceError('Unsupported wallet kind.')


def movement(row, action, operation):
    return operation(wallet_id=row.wallet_id, amount=row.amount + row.transfer_fee,
        event_key=f'withdrawal:{row.reference}:{action}', source_reference=str(row.reference),
        description=f'Withdrawal {action}')


@transaction.atomic
def request_withdrawal(*, user, wallet_id, recipient_id, amount, request_id):
    production_guard()
    wallet = FinanceWallet.objects.select_for_update().get(pk=wallet_id)
    authorize(user, wallet)
    require(wallet.environment == 'LIVE' and wallet.currency == 'NGN', 'LIVE NGN wallet required.')
    amount = positive_money(amount)
    try:
        reference = UUID(str(request_id))
    except (ValueError, TypeError, AttributeError):
        raise FinanceError('Valid request UUID required.')
    existing = WithdrawalRequest.objects.filter(reference=reference).first()
    if existing:
        require(existing.wallet_id == wallet.pk and existing.requested_by_id == user.pk and existing.recipient_id == recipient_id and existing.amount == amount, 'Conflicting withdrawal request.')
        return existing, False
    validate_withdrawal_amount(amount)
    require(wallet.is_active and wallet.withdrawals_enabled, 'Wallet withdrawals are not enabled.')
    recipient = BankRecipient.objects.select_for_update().get(pk=recipient_id, wallet=wallet)
    require(recipient.is_active and recipient.is_verified and recipient.provider == 'PAYSTACK' and bool(recipient.recipient_code), 'Verified Paystack recipient required.')
    # Fee is funded by the institution; provider dispatch must check its cash reserve separately.
    row = WithdrawalRequest.objects.create(reference=reference, wallet=wallet, recipient=recipient,
        requested_by=user, amount=amount, transfer_fee=money(0), status='REQUESTED',
        provider_reference=f'fta-{reference.hex}', recipient_snapshot={
            'recipient_code':recipient.recipient_code, 'bank_code':recipient.bank_code,
            'account_name':recipient.account_name, 'account_last_four':recipient.account_last_four,
            'currency':'NGN'})
    movement(row, 'reserve', reserve_withdrawal)

    # FTA_AUTOMATIC_WITHDRAWAL_V1
    if getattr(settings, 'ACADEMY_AUTO_WITHDRAWAL_APPROVAL', False) is True:
        row.status = 'APPROVED'
        row.approved_by = None
        row.approved_at = timezone.now()
        row.save(update_fields=[
            'status',
            'approved_by',
            'approved_at',
            'updated_at',
        ])

    return row, True


@transaction.atomic
def cancel_request(*, user, withdrawal_id):
    production_guard()
    row = WithdrawalRequest.objects.select_for_update().get(pk=withdrawal_id)
    authorize(user, row.wallet)
    require(row.wallet.environment == 'LIVE', 'LIVE withdrawal required.')
    if row.status == 'CANCELLED':
        return row
    require(row.status in ('REQUESTED', 'APPROVED'), 'Only undispatched requests may be cancelled.')
    movement(row, 'cancel', restore_failed_withdrawal)
    row.status = 'CANCELLED'
    row.completed_at = timezone.now()
    row.save(update_fields=['status','completed_at','updated_at'])
    return row


@transaction.atomic
def approve_request(*, director, withdrawal_id):
    production_guard()
    require_director(director)
    row = WithdrawalRequest.objects.select_for_update().get(pk=withdrawal_id)
    require(row.wallet.environment == 'LIVE' and row.wallet.currency == 'NGN', 'LIVE NGN withdrawal required.')
    if row.status == 'APPROVED':
        return row
    require(row.status == 'REQUESTED', 'Withdrawal must be requested.')
    from .financial_control import guard_dispatch
    guard_dispatch(row)
    authorize(row.requested_by, row.wallet)
    require(row.wallet.is_active and row.wallet.withdrawals_enabled, 'Wallet unavailable.')
    require(row.recipient.is_active and row.recipient.is_verified and row.recipient.wallet_id == row.wallet_id and row.recipient.recipient_code == row.recipient_snapshot.get('recipient_code'), 'Recipient changed or unavailable.')
    row.status = 'APPROVED'
    row.approved_by = director
    row.approved_at = timezone.now()
    row.save(update_fields=['status','approved_by','approved_at','updated_at'])
    return row


@transaction.atomic
def reconcile_verified_transfer(*, withdrawal_id, data):
    """Internal only: data MUST come from authenticated provider verification, never client input."""
    production_guard()
    row = WithdrawalRequest.objects.select_for_update().get(pk=withdrawal_id)
    require(row.wallet.environment == 'LIVE' and row.wallet.currency == 'NGN', 'LIVE NGN withdrawal required.')
    require(isinstance(data, dict) and data.get('reference') == row.provider_reference and data.get('currency') == 'NGN' and type(data.get('amount')) is int and data['amount'] == int(row.amount * 100), 'Transfer identity mismatch.')
    recipient = data.get('recipient')
    require(isinstance(recipient, dict) and recipient.get('recipient_code') == row.recipient_snapshot.get('recipient_code'), 'Transfer recipient mismatch.')
    code = data.get('transfer_code')
    require(isinstance(code, str) and bool(code) and (not row.provider_transfer_code or row.provider_transfer_code == code), 'Transfer code mismatch.')
    status = data.get('status')
    target = {'success':'SUCCESS','failed':'FAILED','reversed':'REVERSED'}.get(status)
    if target is None or row.status == target:
        if not row.provider_transfer_code:
            row.provider_transfer_code = code
            row.save(update_fields=['provider_transfer_code','updated_at'])
        return row
    if row.status == 'PROCESSING':
        movement(row, 'complete' if target == 'SUCCESS' else 'restore', complete_withdrawal if target == 'SUCCESS' else restore_failed_withdrawal)
    elif row.status == 'SUCCESS' and target == 'REVERSED':
        movement(row, 'reverse', restore_reversed_withdrawal)
    else:
        raise FinanceError('Conflicting transfer state; manual reconciliation required.')
    row.status = target
    row.provider_transfer_code = code
    row.completed_at = timezone.now()
    row.save(update_fields=['status','provider_transfer_code','completed_at','updated_at'])
    return row


@transaction.atomic
def fail_undispatched_minimum(*, director, withdrawal_id):
    production_guard()
    require_director(director)

    row = WithdrawalRequest.objects.select_for_update().get(
        pk=withdrawal_id
    )

    require(
        row.wallet.environment == "LIVE"
        and row.wallet.currency == "NGN",
        "LIVE NGN withdrawal required."
    )

    if row.status == "FAILED":
        return row

    require(
        row.status == "APPROVED"
        and not row.provider_transfer_code,
        "Only undispatched withdrawals may be restored."
    )

    require(
        row.amount < MINIMUM_NGN_WITHDRAWAL,
        "Withdrawal meets minimum amount."
    )

    movement(row, "restore", restore_failed_withdrawal)

    row.status = "FAILED"
    row.failure_reason = "Below minimum withdrawal amount of NGN 50.00."
    row.completed_at = timezone.now()

    row.save(update_fields=[
        "status", "failure_reason",
        "completed_at", "updated_at"
    ])

    return row
