"""Load private environment-specific deployment settings."""

import os
import json
import stat
from pathlib import Path
from decimal import Decimal

ALLOWED_SETTINGS = frozenset(['ACADEMY_AUTO_WITHDRAWAL_APPROVAL', 'ACADEMY_DOCUMENT_CREST_PATH', 'ACADEMY_DOCUMENT_DIRECTOR_SIGNATURE_PATH', 'ACADEMY_DOCUMENT_DIRECTOR_USER_IDS', 'ACADEMY_DOCUMENT_DOWNLOADS_ENABLED', 'ACADEMY_DOCUMENT_ID_CARDS_ENABLED', 'ACADEMY_DOCUMENT_LOGO_PATH', 'ACADEMY_DOCUMENT_OFFERS_ENABLED', 'ACADEMY_DOCUMENT_PDF_PREVIEWS_ENABLED', 'ACADEMY_DOCUMENT_PRIVATE_ROOT', 'ACADEMY_DOCUMENT_RECEIPTS_ENABLED', 'ACADEMY_FINANCE_LIVE_PAYOUTS_ENABLED', 'ACADEMY_FINANCIAL_EVIDENCE_CAPTURE_ENABLED', 'ACADEMY_INTERNAL_FX_ENABLED', 'ACADEMY_INTERNAL_FX_RATE', 'ACADEMY_PAYSTACK_TRANSFERS_ENABLED', 'ACADEMY_PRIVATE_RESOURCE_ROOT', 'ACADEMY_PROFESSIONAL_ACTIVATION_ENABLED', 'ACADEMY_PROFESSIONAL_ADMISSIONS_ENABLED', 'ACADEMY_PROFESSIONAL_ASSESSMENTS_ENABLED', 'ACADEMY_PROFESSIONAL_BILLING_ENABLED', 'ACADEMY_PROFESSIONAL_COMPLETION_ENABLED', 'ACADEMY_PROFESSIONAL_FIXTURE_TEST_ENABLED', 'ACADEMY_PROFESSIONAL_LEARNING_ENABLED', 'ACADEMY_PROFESSIONAL_LIVE_SETTLEMENT_ENABLED', 'ACADEMY_PUBLIC_URL', 'ACADEMY_TREASURY_CLEARANCE', 'ACADEMY_TREASURY_REFUND_RESERVE', 'ACADEMY_TREASURY_TRANSFER_FEE_BUFFER', 'ACADEMY_WELCOME_DASHBOARD_URL', 'ACADEMY_WELCOME_DIRECTOR_ID', 'ALLOWED_HOSTS', 'CORS_ALLOWED_ORIGINS', 'CSRF_COOKIE_SECURE', 'CSRF_TRUSTED_ORIGINS', 'DEBUG', 'FTA_ACADEMY_HOST', 'FTA_ACADEMY_ORIGIN', 'FTA_RECRUITMENT_EMAIL_ENABLED', 'FTA_TEACHER_RECRUITMENT_OPEN', 'LOGGING', 'MEDIA_STUDIO_FACTORY_PUBLICATION_ENABLED', 'MEDIA_STUDIO_FACTORY_VERIFIED_PROGRAMMES', 'MEDIA_STUDIO_MAX_CONCURRENT_EXPORTS', 'MEDIA_STUDIO_MAX_CONCURRENT_JOBS', 'MEDIA_STUDIO_PROFESSIONAL_PUBLICATION_ENABLED', 'MEDIA_STUDIO_PUBLICATION_ENABLED', 'MEDIA_STUDIO_ROOT', 'MEDIA_STUDIO_TRANSCRIPTION_PYTHON', 'ROOT_URLCONF', 'SECURE_PROXY_SSL_HEADER', 'SESSION_COOKIE_SECURE'])

def decode(item):
    kind = item["type"]
    value = item["value"]

    if kind == "scalar":
        return value
    if kind == "path":
        return Path(value)
    if kind == "decimal":
        return Decimal(value)
    if kind == "tuple":
        return tuple(map(decode, value))
    if kind == "set":
        return set(map(decode, value))
    if kind == "list":
        return list(map(decode, value))
    if kind == "dict":
        return {k: decode(v) for k, v in value.items()}

    raise ValueError("Unsupported deployment setting type.")

def read_profile():
    filename = os.environ.get("FTA_DEPLOYMENT_PROFILE")

    if not filename:
        if os.environ.get("FTA_DEPLOYMENT_PROFILE_REQUIRED") == "1":
            raise RuntimeError("Required deployment profile missing.")
        return None

    path = Path(filename)

    if path.is_symlink() or not path.is_file():
        raise RuntimeError("Invalid deployment profile path.")

    if stat.S_IMODE(path.stat().st_mode) & 0o022:
        raise RuntimeError("Deployment profile must not be group/world writable.")

    profile = json.loads(path.read_text())

    if profile["role"] not in {
        "mac", "academy", "media-web", "media-worker"
    }:
        raise RuntimeError("Invalid deployment profile role.")

    expected = os.environ.get("FTA_EXPECTED_PROFILE_ROLE")

    if expected and profile["role"] != expected:
        raise RuntimeError("Incorrect deployment profile for this service.")

    unknown = set(profile["values"]) - ALLOWED_SETTINGS

    if unknown:
        raise RuntimeError("Unknown deployment settings: " + ", ".join(sorted(unknown)))

    return profile

def apply_deployment_profile(namespace, stage):
    profile = read_profile()

    if profile is None:
        return

    role = profile["role"]

    if stage == "base" and role.startswith("media-"):
        return

    if stage == "media" and not role.startswith("media-"):
        raise RuntimeError("Media service requires its own profile.")

    values = {
        name: decode(item)
        for name, item in profile["values"].items()
    }

    if role != "mac" and values.get("DEBUG") is not False:
        raise RuntimeError("Production DEBUG must remain disabled.")

    expected_urlconf = (
        "ABtechnologies.media_studio_urls"
        if role.startswith("media-")
        else "ABtechnologies.urls"
    )

    if values.get("ROOT_URLCONF", expected_urlconf) != expected_urlconf:
        raise RuntimeError("Incorrect URL configuration in deployment profile.")

    namespace.update(values)

def verify_effective_profile(settings):
    profile = read_profile()

    if profile is None:
        raise RuntimeError("No active deployment profile.")

    differences = []

    for name, item in profile["values"].items():
        if not hasattr(settings, name) or getattr(settings, name) != decode(item):
            differences.append(name)

    if differences:
        raise RuntimeError(
            "Effective settings differ: " + ", ".join(differences)
        )

    return len(profile["values"])
