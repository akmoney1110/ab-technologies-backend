from .settings import *
from pathlib import Path

DEBUG = False

ALLOWED_HOSTS = ["localhost", "127.0.0.1"]

CSRF_TRUSTED_ORIGINS = []

MEDIA_STUDIO_ROOT = Path(BASE_DIR) / "private_media_studio"

MEDIA_STUDIO_TRANSCRIPTION_PYTHON = Path(BASE_DIR) / ".media-transcription-venv/bin/python"

MEDIA_STUDIO_MAX_CONCURRENT_JOBS = 1
MEDIA_STUDIO_MAX_CONCURRENT_EXPORTS = 1

MEDIA_STUDIO_PUBLICATION_ENABLED = False
MEDIA_STUDIO_PROFESSIONAL_PUBLICATION_ENABLED = False

SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True

ROOT_URLCONF = "ABtechnologies.media_studio_urls"

# BEGIN FTA_FACTORY_INTEGRATION_V2
ACADEMY_PRIVATE_RESOURCE_ROOT = Path(BASE_DIR) / "private_learning_resources"
MEDIA_STUDIO_FACTORY_PUBLICATION_ENABLED = False
MEDIA_STUDIO_FACTORY_VERIFIED_PROGRAMMES = ()
# END FTA_FACTORY_INTEGRATION_V2


from ABtechnologies.deployment_profile import apply_deployment_profile as _fta_apply_profile
_fta_apply_profile(globals(), "media")
