from django.db import transaction
from django.utils.dateparse import parse_datetime
from uuid import UUID
from .services.financial_control import restriction, earning_state
from .services.ledger import _post_entries, positive_money, ZERO
from .models import CommissionEarning, AcademicTermEntitlement, LedgerEntry
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError
from .director_records_api import DirectorRecordsBase
from .director_approval_api import authorize_decision
from .models import FinanceWallet, WithdrawalRequest, FinancialRestriction, FinancialWithdrawalHold, FinancialControlEvent
from .services.ledger import wallet_summary, wallet_balances, money, FinanceError, restore_failed_withdrawal
from .services.withdrawal_core import movement

class DirectorFinancialControl(DirectorRecordsBase):
    def get(self, request):
        wallets = FinanceWallet.objects.filter(kind__in=['TEACHER','REFERRAL'], environment='LIVE').select_related('owner').order_by('owner_id','currency')
        result=[]
        for w in wallets:
            r=restriction(w)
            rows=WithdrawalRequest.objects.filter(wallet=w).order_by('-pk')
            result.append(dict(wallet_summary(w), earnings=earning_rows(w), expires_at=r.expires_at if r else None, restriction_updated_at=r.updated_at if r else None, id=w.pk, name=str(getattr(w.owner,'full_name','') or w.owner.email), email=w.owner.email, block=bool(r and r.block_withdrawals), hold=bool(r and r.hold_pending), frozen=str(r.frozen_amount if r else 0), withdrawals=[dict(id=x.pk,status=x.status,amount=str(x.amount),held=FinancialWithdrawalHold.objects.filter(withdrawal=x,active=True).exists()) for x in rows], history=list(FinancialControlEvent.objects.filter(wallet=w).order_by('-pk').values('action','reason','evidence','actor_id','created_at')[:30])))
        return Response(result)
    def post(self, request):
        action,reason=authorize_decision(request)
        d=request.data
        if action == 'FAST_TRACK_BATCH':
            from .services.fast_track import fast_track_batch
            try:
                result = fast_track_batch(
                    director=request.user,
                    wallet_id=d.get('wallet_id'),
                    earnings=d.get('earnings'),
                    reason=reason,
                )
            except (FinanceError, ValueError, TypeError) as exc:
                raise ValidationError(str(exc))
            return Response(result)
        if action == 'FAST_TRACK_EARNING':
            from .services.fast_track import fast_track_earning
            try:
                result = fast_track_earning(
                    director=request.user,
                    wallet_id=d.get('wallet_id'),
                    earning_type=d.get('earning_type'),
                    earning_id=d.get('earning_id'),
                    reason=reason,
                )
            except (FinanceError, ValueError, TypeError) as exc:
                raise ValidationError(str(exc))
            return Response(result)
        try:
            with transaction.atomic():
                row=None
                if action in ['HOLD_WITHDRAWAL','RELEASE_WITHDRAWAL','REJECT','REVOKE','CANCEL_WITHDRAWAL']:
                    row=get_object_or_404(WithdrawalRequest.objects.select_for_update(),pk=d.get('withdrawal_id'),wallet_id=d.get('wallet_id'))
                if action in ['HOLD_EARNING','RELEASE_EARNING','REVERSE_EARNING','RESTORE_EARNING']:
                    model=CommissionEarning if d.get('earning_type')=='commission' else AcademicTermEntitlement if d.get('earning_type')=='term' else None
                    if model is None: raise FinanceError('Invalid earning type.')
                    get_object_or_404(model.objects.select_for_update(),pk=d.get('earning_id'))
                w=get_object_or_404(FinanceWallet.objects.select_for_update(),pk=d.get('wallet_id'),kind__in=['TEACHER','REFERRAL'],environment='LIVE')
                if action in ['SET_RESTRICTION','RELEASE_ALL']:
                    if action=='RELEASE_ALL': d={**d,'block':False,'hold':False,'frozen':'0','expires_at':None}
                    if type(d.get('block')) is not bool or type(d.get('hold')) is not bool: raise FinanceError('Boolean restrictions required.')
                    amount=money(d.get('frozen'))
                    if amount<0 or (amount>0 and amount>wallet_balances(w)['AVAILABLE']): raise FinanceError('Freeze amount exceeds available balance.')
                    r,_=FinancialRestriction.objects.get_or_create(wallet=w)
                    before=dict(block=r.block_withdrawals,hold=r.hold_pending,frozen=str(r.frozen_amount))
                    expiry=parse_datetime(d['expires_at']) if d.get('expires_at') else None
                    if d.get('expires_at') and (expiry is None or timezone.is_naive(expiry) or expiry<=timezone.now()): raise FinanceError('Future timezone-aware expiration required.')
                    r.block_withdrawals=d['block']; r.hold_pending=d['hold']; r.frozen_amount=amount; r.expires_at=expiry; r.save()
                    evidence=dict(before=before,after=dict(block=r.block_withdrawals,hold=r.hold_pending,frozen=str(amount)))
                elif action in ['HOLD_EARNING','RELEASE_EARNING','REVERSE_EARNING','RESTORE_EARNING']:
                    evidence=adjust(w,d,action)
                elif row:
                    if row.status not in ['REQUESTED','APPROVED']: raise FinanceError('Only undispatched withdrawals can be controlled.')
                    before=row.status
                    if action in ['HOLD_WITHDRAWAL','RELEASE_WITHDRAWAL','REVOKE']:
                        FinancialWithdrawalHold.objects.update_or_create(withdrawal=row,defaults={'active':action!='RELEASE_WITHDRAWAL'})
                        if action=='REVOKE':
                            if row.status!='APPROVED': raise FinanceError('Approval required.')
                            row.status='REQUESTED'; row.approved_by=None; row.approved_at=None; row.save(update_fields=['status','approved_by','approved_at','updated_at'])
                    elif action in ['REJECT','CANCEL_WITHDRAWAL']:
                        movement(row,'director-reject',restore_failed_withdrawal)
                        row.status='CANCELLED' if action=='CANCEL_WITHDRAWAL' else 'REJECTED'; row.completed_at=timezone.now(); row.save(update_fields=['status','completed_at','updated_at'])
                    evidence=dict(withdrawal_id=row.pk,before=before,after=row.status,amount=str(row.amount))
                else: raise FinanceError('Unsupported action.')
                FinancialControlEvent.objects.create(wallet=w,actor=request.user,action=action,reason=reason,evidence=evidence)
        except (FinanceError,ValueError,TypeError) as exc: raise ValidationError(str(exc))
        return Response({'ok':True})


def sources(w):
    for e in CommissionEarning.objects.filter(wallet=w).order_by('-pk'):
        yield 'commission',e,'earning:'+str(e.reference)
    if w.kind=='TEACHER':
        for e in AcademicTermEntitlement.objects.filter(teacher_id=w.owner_id,currency=w.currency,environment=w.environment).order_by('-pk'):
            yield 'term',e,'term:'+str(e.pk)

def earning_rows(w):
    result=[]
    for kind,e,key in sources(w):
        held,rev=earning_state(w,key)
        from .services.fast_track import fast_track_preview
        eligible, due = fast_track_preview(w, e, kind)
        result.append(dict(
            id=e.pk,
            type=kind,
            status=e.status,
            amount=str(e.amount),
            held=held,
            reversed=str(rev),
            net=str(e.amount-rev),
            fast_track_eligible=eligible,
            release_due_at=due,
        ))
    return result

def adjust(w,d,action):
    kind=d.get('earning_type')
    if kind=='commission':
        e=get_object_or_404(CommissionEarning,pk=d.get('earning_id'),wallet=w)
        key='earning:'+str(e.reference)
    else:
        if w.kind!='TEACHER': raise FinanceError('Teacher wallet required.')
        e=get_object_or_404(AcademicTermEntitlement,pk=d.get('earning_id'),teacher_id=w.owner_id,currency=w.currency,environment=w.environment)
        key='term:'+str(e.pk)
    if e.status not in ['PENDING','PENDING_FULFILLMENT','FULFILLED','AVAILABLE']:
        raise FinanceError('Earning not eligible.')
    held,rev=earning_state(w,key)
    evidence=dict(earning_key=key,earning_id=e.pk,earning_type=kind)
    if action in ['HOLD_EARNING','RELEASE_EARNING']:
        if e.status=='AVAILABLE': raise FinanceError('Use wallet freeze for available earnings.')
        return evidence
    # Conservative: no attribution of pooled available money after any withdrawal.
    if e.status=='AVAILABLE' and WithdrawalRequest.objects.filter(wallet=w).exists():
        raise FinanceError('Available earning adjustment requires withdrawal attribution review.')
    bucket='AVAILABLE' if e.status=='AVAILABLE' else 'PENDING'
    credit=LedgerEntry.objects.filter(wallet=w,event_key=key+':credit:0',bucket='PENDING',amount=e.amount).exists()
    if not credit: raise FinanceError('Original earning credit not verified.')
    if bucket=='AVAILABLE' and not LedgerEntry.objects.filter(wallet=w,event_key=key+':release:1',bucket='AVAILABLE',amount=e.amount).exists():
        raise FinanceError('Original release not verified.')
    amount=positive_money(d.get('amount'))
    token=str(UUID(str(d.get('operation_id'))))
    event_key='director-adjust:'+token
    previous=LedgerEntry.objects.filter(event_key=event_key+':0').first()
    signed=-amount if action=='REVERSE_EARNING' else amount
    if previous:
        raise FinanceError('Operation already recorded; refresh before retrying.')
    if action=='REVERSE_EARNING' and amount>e.amount-rev: raise FinanceError('Amount exceeds remaining entitlement.')
    if action=='RESTORE_EARNING' and amount>rev: raise FinanceError('Amount exceeds outstanding reversal.')
    r=restriction(w)
    if signed<ZERO and bucket=='AVAILABLE' and r and wallet_balances(w)[bucket]+signed<r.frozen_amount:
        raise FinanceError('Release frozen funds before adjusting.')
    _post_entries(wallet_id=w.pk,event_key=event_key,source_reference=str(e.allocation.reference),description=action,entries=[(bucket,signed)],metadata={'earning_key':key},allow_inactive=True)
    return dict(evidence,amount=str(amount),bucket=bucket,operation_id=token)
