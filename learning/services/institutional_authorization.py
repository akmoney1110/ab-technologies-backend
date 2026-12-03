"""Authorization foundation only. No official PDF release or approval endpoint."""
import hashlib
import json
from django.core.exceptions import ValidationError

def document_fingerprint(document):
    payload = {key: getattr(document, key) for key in ('reference','number','verification_code','owner_id','academy_application_id','professional_application_id','kind','snapshot','issued_at')}
    payload['reference'] = str(payload['reference'])
    payload['issued_at'] = payload['issued_at'].isoformat()
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False).encode('utf-8')).hexdigest()

def require_official_release(*args, **kwargs):
    raise ValidationError('Official release is not implemented and remains blocked.')
