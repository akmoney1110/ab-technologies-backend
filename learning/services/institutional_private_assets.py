"""Private asset preflight; never authorizes official issuance."""
from pathlib import Path
from django.conf import settings
from django.core.exceptions import ValidationError
from .institutional_branding import branding_assets

KEYS = ('ACADEMY_DOCUMENT_LOGO_PATH', 'ACADEMY_DOCUMENT_CREST_PATH', 'ACADEMY_DOCUMENT_DIRECTOR_SIGNATURE_PATH')

def private_assets(division):
    root = Path(getattr(settings, 'ACADEMY_DOCUMENT_PRIVATE_ROOT', '') or '.')
    if not root.is_absolute() or not root.is_dir():
        raise ValidationError('Configure an absolute private asset directory.')
    root = root.resolve()
    for key in ('MEDIA_ROOT', 'STATIC_ROOT'):
        value = getattr(settings, key, None)
        if value and root.is_relative_to(Path(value).resolve()):
            raise ValidationError('Branding directory must not be publicly served.')
    for key in KEYS:
        value = getattr(settings, key, '')
        path = Path(value or '.')
        if not path.is_absolute() or not path.resolve().is_relative_to(root) or not path.is_file():
            raise ValidationError('Missing or non-private asset: ' + key)
        if path.resolve().stat().st_mode & 0o077:
            raise ValidationError('Restrict asset permissions to owner: ' + key)
    assets = branding_assets(division)
    if not all(assets.values()):
        raise ValidationError('Incomplete branding assets.')
    return assets
