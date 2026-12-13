"""Fail-closed USD receipt clearance using authenticated Flutterwave v3 lookups."""
from urllib.parse import urlencode
from django.utils import timezone
from .provider_settlements import provider_get
from .ledger import money
from .withdrawal_core import require, production_guard

def authorize_usd(allocation):
    production_guard()
    require(allocation.environment == 'LIVE' and allocation.provider == 'FLUTTERWAVE' and allocation.currency == 'USD', 'LIVE Flutterwave USD required.')
    payment = allocation.academic_payment or allocation.professional_payment
    ref = str(allocation.provider_reference)
    require(ref.isdigit() and payment is not None, 'Invalid payment identity.')
    data = provider_get(provider='FLUTTERWAVE', path='/transactions/'+ref+'/verify').get('data')
    require(isinstance(data,dict) and str(data.get('id')) == ref and data.get('tx_ref') == payment.checkout_reference and data.get('currency') == 'USD' and data.get('status') == 'successful' and money(data.get('amount')) == allocation.gross_amount, 'USD payment verification mismatch.')
    # Explicit date range and all documented chargeback states, avoiding provider defaults.
    params = dict(id=ref,currency='USD', **{'from':payment.verified_at.date().isoformat(),'to':timezone.now().date().isoformat()})
    for endpoint,status in [('/refunds',None)]+[('/chargebacks',s) for s in ('lost','won','initiated','accepted','declined')]:
        query=dict(params,page=1)
        if status:query['status']=status
        response=provider_get(provider='FLUTTERWAVE',path=endpoint+'?'+urlencode(query))
        rows=response.get('data'); meta=response.get('meta')
        page=meta.get('page_info') if isinstance(meta,dict) else None
        require(isinstance(rows,list) and isinstance(page,dict) and type(page.get('total')) is int and page['total']==0 and not rows, 'USD refund/chargeback review required or incomplete provider response.')
    return True

def scan_usd():
    from academy_finance.models import RevenueAllocation
    for row in RevenueAllocation.objects.filter(environment='LIVE',currency='USD').iterator(chunk_size=100):
        authorize_usd(row)
