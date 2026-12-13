"""Read-only provider discovery and reconciliation evidence. No transfer submission."""
from urllib.parse import quote
import requests
import os
from decimal import Decimal, InvalidOperation
from django.conf import settings
from .withdrawal_core import production_guard, require
from .ledger import FinanceError

BASE = 'https://api.flutterwave.com/v3'

def get(path, params=None):
    key = (getattr(settings, "ACADEMY_FLUTTERWAVE_PAYOUT_SECRET_KEY", "") or os.getenv("FLUTTERWAVE_LIVE_SECRET_KEY") or os.getenv("FLUTTERWAVE_SECRET_KEY", ""))
    require(isinstance(key, str) and bool(key) and 'TEST' not in key.upper(), 'Configure live Flutterwave payout credentials.')
    try:
        response = requests.get(BASE + path, params=params, headers={'Authorization': 'Bearer '+key, 'Accept':'application/json'}, timeout=(5, 20), allow_redirects=False)
        response.raise_for_status()
        body = response.json()
    except (requests.RequestException, ValueError):
        raise FinanceError('Flutterwave lookup unavailable; no wallet changes made.') from None
    require(isinstance(body, dict) and body.get('status') == 'success' and 'data' in body, 'Unverified Flutterwave response.')
    return body['data']

def banks(country):
    require(country in COUNTRIES, "Unsupported bank discovery country.")
    rows = get('/banks/'+country)
    require(isinstance(rows,list), 'Unexpected bank response.')
    return [{'code':str(r['code']), 'name':str(r['name'])} for r in rows if isinstance(r,dict) and r.get('code') and r.get('name')]

def transfer_evidence(row):
    production_guard()
    require(row.wallet.currency == 'USD' and row.wallet.environment == 'LIVE' and row.wallet.kind == 'REFERRAL' and row.recipient_snapshot.get('provider') == 'FLUTTERWAVE', 'LIVE Flutterwave partner withdrawal required.')
    require(row.provider_reference == 'fta-usd-'+row.reference.hex, 'Invalid reference.')
    rows = get('/transfers', {'reference':row.provider_reference})
    require(isinstance(rows,list), 'Unexpected transfer lookup response.')
    matches = [r for r in rows if isinstance(r,dict) and r.get('reference') == row.provider_reference]
    require(len(matches)==1 and str(matches[0].get('id','')).isdigit(), 'Transfer not uniquely located; keep funds reserved.')
    data = get('/transfers/'+quote(str(matches[0]['id']),safe=''))
    require(isinstance(data,dict) and data.get('reference') == row.provider_reference and str(data.get('id')) == str(matches[0]['id']), 'Transfer identity mismatch.')
    return {k:data.get(k) for k in ('id','reference','status','currency','amount','debit_currency','fee')}


COUNTRIES = {"CM":"XAF", "CI":"XOF", "SN":"XOF", "GH":"GHS", "KE":"KES", "MW":"MWK", "NG":"NGN", "SL":"SLL", "TZ":"TZS", "UG":"UGX", "ZA":"ZAR", "ZM":"ZMW", "GB":"GBP", "US":"USD"}

def decimal_value(value):
    try:
        result = Decimal(str(value))
        require(result.is_finite() and result > 0, "Invalid positive amount.")
        return result
    except (InvalidOperation, ValueError, TypeError):
        raise FinanceError("Invalid numeric provider evidence.") from None

def quote_transfer(source, destination, amount):
    require(source in ("USD", "NGN") and destination in set(COUNTRIES.values()) | {"EUR"} and source != destination, "Unsupported quote pair.")
    amount = decimal_value(amount)
    require(amount == amount.to_integral_value() and amount <= 2147483647, "Destination amount must be a positive whole unit.")
    data = get("/transfers/rates", {"source_currency":source,"destination_currency":destination,"amount":int(amount)})
    require(isinstance(data, dict) and isinstance(data.get("source"),dict) and isinstance(data.get("destination"),dict), "Invalid quote response.")
    src, dst = data["source"], data["destination"]
    require(src.get("currency") == source and dst.get("currency") == destination and decimal_value(dst.get("amount")) == amount, "Quote currency or amount mismatch.")
    return {"source_currency":source,"destination_currency":destination,"source_amount":str(decimal_value(src.get("amount"))),"destination_amount":str(amount),"rate":str(decimal_value(data.get("rate"))),"fees_included":False,"executable":False}
