"""Read-only preflight. Never authorizes official issuance."""
from types import SimpleNamespace
from django.conf import settings
from django.core.exceptions import ValidationError
from .institutional_branding import branding_assets, verification_url, qr_drawing


def readiness_report():
    checks = {}
    for division in ('ACADEMY', 'PROFESSIONAL'):
        try:
            assets = branding_assets(division)
            checks[division.lower() + '_logo'] = assets['logo'] is not None
            checks[division.lower() + '_signature'] = assets['signature'] is not None
        except ValidationError:
            checks[division.lower() + '_logo'] = False
            checks[division.lower() + '_signature'] = False
    try:
        specimen = SimpleNamespace(kind='OFR', revoked_at=None, number='FTA-OFR-2027-000001', verification_code='A'*43)
        qr_drawing(verification_url(specimen))
        checks['verification_url_and_qr_configuration'] = True
    except (ValidationError, ValueError, TypeError):
        checks['verification_url_and_qr_configuration'] = False
    checks['verification_api_enabled'] = bool(getattr(settings, 'ACADEMY_DOCUMENT_VERIFICATION_ENABLED', False))
    return {'checks': checks, 'configuration_ready': all(checks.values()), 'official_issuance_ready': False,
            'blockers': ['Official renderer integration and authorization not implemented', 'Verification page and QR scanning not verified', 'Production settlement not implemented for paid documents']}
