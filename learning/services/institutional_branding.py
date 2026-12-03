"""Shared branding assets and verification QR primitives. No official issuance."""
import re
from pathlib import Path
from urllib.parse import urlsplit, urlencode
from django.conf import settings
from django.core.exceptions import ValidationError
from reportlab.graphics.barcode.qr import QrCodeWidget
from reportlab.graphics.shapes import Drawing
from reportlab.lib.utils import ImageReader


def branding_assets(division):
    if division not in ('ACADEMY', 'PROFESSIONAL'):
        raise ValidationError('Unknown division.')
    key = 'ACADEMY_DOCUMENT_LOGO_PATH' if division == 'ACADEMY' else 'ACADEMY_DOCUMENT_CREST_PATH'
    return {'logo': _asset(key), 'signature': _asset('ACADEMY_DOCUMENT_DIRECTOR_SIGNATURE_PATH')}


def _asset(key):
    value = getattr(settings, key, '')
    if not value:
        return None
    path = Path(value)
    if not path.is_absolute() or not path.is_file() or path.suffix.lower() != '.png' or path.stat().st_size > 5_000_000:
        raise ValidationError('Invalid configured branding asset: '+key)
    try:
        reader = ImageReader(str(path))
        w,h = reader.getSize()
        if not (0 < w <= 4000 and 0 < h <= 4000):
            raise ValueError('Invalid dimensions')
        reader.getRGBData()
    except Exception as exc:
        raise ValidationError('Unreadable branding asset: '+key) from exc
    return reader


def verification_url(document):
    """For future authorized official rendering only. Never log the result."""
    if document.kind not in ('OFR','ADM','IDC') or document.revoked_at:
        raise ValidationError('Document cannot be verified.')
    number, code = document.number, document.verification_code
    if not isinstance(number,str) or not re.fullmatch(r'FTA-'+document.kind+r'-[0-9]{4}-[0-9]{6,20}',number) or not isinstance(code,str) or not re.fullmatch(r'[A-Za-z0-9_-]{43}',code):
        raise ValidationError('Invalid verification credentials.')
    base = getattr(settings,'ACADEMY_DOCUMENT_VERIFICATION_PAGE_URL','')
    parsed = urlsplit(base)
    if parsed.scheme != 'https' or not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment or not parsed.path or any(c.isspace() for c in base):
        raise ValidationError('Configure an HTTPS verification page URL.')
    # Fragment avoids sending credentials in the initial HTTP request.
    return base+'#'+urlencode({'number':number,'verification_code':code})


def qr_drawing(payload, size=100):
    if not isinstance(payload,str) or not payload or len(payload)>1024 or not 40<=size<=300:
        raise ValidationError('Invalid QR input.')
    qr=QrCodeWidget(payload,barLevel='M',barBorder=4)
    x1,y1,x2,y2=qr.getBounds()
    scale=size/(x2-x1)
    drawing=Drawing(size,size,transform=[scale,0,0,scale,-x1*scale,-y1*scale])
    drawing.add(qr)
    return drawing


def preview_qr(size=100):
    return qr_drawing('FIRST TECH ACADEMY - SPECIMEN ONLY - NOT VALID',size)


# Local development support; production validation remains unchanged.
_original_verification_url = verification_url

def verification_url(doc):
    from django.conf import settings
    from urllib.parse import urlsplit
    from django.test.utils import override_settings

    url = settings.ACADEMY_DOCUMENT_VERIFICATION_PAGE_URL
    parsed = urlsplit(url)

    if (
        settings.DEBUG
        and parsed.scheme == "http"
        and parsed.hostname in ("localhost", "127.0.0.1", "::1")
        and not parsed.username
        and not parsed.password
    ):
        secure_url = parsed._replace(scheme="https").geturl()

        with override_settings(
            ACADEMY_DOCUMENT_VERIFICATION_PAGE_URL=secure_url
        ):
            result = _original_verification_url(doc)

        return result.replace("https://", "http://", 1)

    return _original_verification_url(doc)
