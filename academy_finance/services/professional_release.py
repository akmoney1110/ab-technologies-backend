from django.db import transaction
from django.utils import timezone
from academy_finance.models import CommissionEarning, FinanceWallet
from .live_earning_release import validate_allocation, validate_credit
from .ledger import FinanceError, release_pending
from .referrals import require_director

@transaction.atomic
def approve_and_release(*, earning_id, director, evidence):
    require_director(director)
    if not isinstance(evidence,str) or not 20 <= len(evidence.strip()) <= 4000:
        raise FinanceError('Documented teaching fulfillment required.')
    earning=CommissionEarning.objects.select_for_update().get(pk=earning_id)
    wallet=FinanceWallet.objects.select_for_update().get(pk=earning.wallet_id)
    allocation=earning.allocation
    if not allocation.professional_payment_id or allocation.environment!='LIVE' or wallet.environment!='LIVE' or wallet.kind!='TEACHER' or not wallet.owner.is_active or wallet.owner.role!='TEACHER':
        raise FinanceError('Active professional LIVE teacher earning required.')
    if earning.status=='AVAILABLE': return earning
    if earning.status!='PENDING' or wallet.owner_id not in allocation.policy_snapshot['teacher_ids']:
        raise FinanceError('Invalid pending professional entitlement.')
    validate_allocation(allocation)
    validate_credit(wallet,earning.amount,f'earning:{earning.reference}:credit',allocation)
    release_pending(wallet_id=wallet.pk,amount=earning.amount,event_key=f'earning:{earning.reference}:release',source_reference=str(allocation.reference),description='Approved professional teaching fulfillment')
    earning.entitlement_snapshot={**earning.entitlement_snapshot,'fulfillment_evidence':evidence.strip(),'fulfilled_by':director.pk,'fulfilled_at':timezone.now().isoformat()}
    earning.status='AVAILABLE'; earning.released_at=timezone.now(); earning.released_by=director
    earning.save(update_fields=['entitlement_snapshot','status','released_at','released_by'])
    return earning
