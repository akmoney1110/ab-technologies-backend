"""Shared local and production settings for ABtechnologies."""
import os
from pathlib import Path
from datetime import timedelta
from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / '.env')

def flag(name, default=False):
    return os.getenv(name, str(default)).strip().lower() in {'1', 'true', 'yes', 'on'}

def csv(name, default=''):
    return [v.strip() for v in os.getenv(name, default).split(',') if v.strip()]

PRODUCTION = os.getenv('DJANGO_ENV', 'development').lower() == 'production'
DEBUG = not PRODUCTION
SECRET_KEY = os.getenv('DJANGO_SECRET_KEY', '')
if not SECRET_KEY:
    raise ImproperlyConfigured('DJANGO_SECRET_KEY must be set in the environment')
ALLOWED_HOSTS = csv('DJANGO_ALLOWED_HOSTS', 'abtechbridge.com,www.abtechbridge.com,localhost,127.0.0.1' if PRODUCTION else 'localhost,127.0.0.1')
DATA_UPLOAD_MAX_NUMBER_FIELDS = 5000
INSTALLED_APPS = [
    'django.contrib.admin', 'django.contrib.auth', 'django.contrib.contenttypes',
    'django.contrib.sessions', 'django.contrib.messages', 'django.contrib.staticfiles',
    'corsheaders', 'crm', 'storages', 'rest_framework', 'knowledge', 'proposals',
    'authentication', 'organizations', 'projects', 'procurement', 'invoices',
    'support', 'payments', 'learning', 'django.contrib.humanize', 'ai',
    'rest_framework_simplejwt.token_blacklist',
]
AUTH_USER_MODEL = 'authentication.User'
MIDDLEWARE = [
    'corsheaders.middleware.CorsMiddleware', 'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware', 'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware', 'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware', 'django.middleware.clickjacking.XFrameOptionsMiddleware',
]
ROOT_URLCONF = 'ABtechnologies.urls'
WSGI_APPLICATION = 'ABtechnologies.wsgi.application'
TEMPLATES = [{'BACKEND': 'django.template.backends.django.DjangoTemplates', 'DIRS': [], 'APP_DIRS': True,
    'OPTIONS': {'context_processors': ['django.template.context_processors.request',
    'django.contrib.auth.context_processors.auth', 'django.contrib.messages.context_processors.messages']}}]
FRONTEND_URL = os.getenv('FRONTEND_URL', 'https://abtechbridge.com' if PRODUCTION else 'http://localhost:5173').rstrip('/')
CLIENT_APP_URL = FRONTEND_URL
CLIENT_PORTAL_URL = FRONTEND_URL + '/portal'
ACADEMY_PUBLIC_URL = os.getenv('ACADEMY_PUBLIC_URL', FRONTEND_URL).rstrip('/')
_origins = 'https://abtechbridge.com,https://www.abtechbridge.com' if PRODUCTION else 'http://localhost:5173,http://127.0.0.1:5173,http://localhost:8080,http://127.0.0.1:8080'
CORS_ALLOWED_ORIGINS = csv('CORS_ALLOWED_ORIGINS', _origins)
CSRF_TRUSTED_ORIGINS = csv('CSRF_TRUSTED_ORIGINS', _origins)
SESSION_COOKIE_SECURE = PRODUCTION
CSRF_COOKIE_SECURE = PRODUCTION
if PRODUCTION:
    for name in ('DB_NAME', 'DB_USER', 'DB_PASSWORD'):
        if not os.getenv(name):
            raise ImproperlyConfigured(f'{name} must be set in production')
    DATABASES = {'default': {'ENGINE': 'django.db.backends.postgresql', 'NAME': os.environ['DB_NAME'],
        'USER': os.environ['DB_USER'], 'PASSWORD': os.environ['DB_PASSWORD'],
        'HOST': os.getenv('DB_HOST', '127.0.0.1'), 'PORT': os.getenv('DB_PORT', '5432')}}
else:
    DATABASES = {'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': BASE_DIR / 'db.sqlite3'}}
PAYSTACK_SECRET_KEY = os.getenv('PAYSTACK_SECRET_KEY', '')
PAYSTACK_PUBLIC_KEY = os.getenv('PAYSTACK_PUBLIC_KEY', '')
PAYSTACK_CALLBACK_URL = os.getenv('PAYSTACK_CALLBACK_URL', '')
MAILCHIMP_API_KEY = os.getenv('MAILCHIMP_API_KEY', '')
DEFAULT_FROM_EMAIL = os.getenv('DEFAULT_FROM_EMAIL', 'info@goldenprediction.com')
MAILCHIMP_FROM_EMAIL = os.getenv('MAILCHIMP_FROM_EMAIL', DEFAULT_FROM_EMAIL)
MAILCHIMP_FROM_NAME = 'First Tech Academy'
ACADEMY_EMAIL_VERIFICATION_REQUIRED = True
EMAIL_OTP_LENGTH = 6
EMAIL_OTP_EXPIRY_SECONDS = 300
EMAIL_OTP_RESEND_SECONDS = 60
EMAIL_OTP_MAX_ATTEMPTS = 5
EMAIL_OTP_MAX_SENDS_PER_HOUR = 5
R2_ACCOUNT_ID = os.getenv('R2_ACCOUNT_ID', '')
R2_ACCESS_KEY_ID = os.getenv('R2_ACCESS_KEY_ID', '')
R2_SECRET_ACCESS_KEY = os.getenv('R2_SECRET_ACCESS_KEY', '')
R2_BUCKET_NAME = os.getenv('R2_BUCKET_NAME', '')
R2_REGION = os.getenv('R2_REGION', 'auto')
R2_ENDPOINT_URL = f'https://{R2_ACCOUNT_ID}.r2.cloudflarestorage.com' if R2_ACCOUNT_ID else ''
STORAGES = {'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
    'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'},
    'academic_recordings': {'BACKEND': 'storages.backends.s3.S3Storage', 'OPTIONS': {
        'access_key': R2_ACCESS_KEY_ID, 'secret_key': R2_SECRET_ACCESS_KEY, 'bucket_name': R2_BUCKET_NAME,
        'endpoint_url': R2_ENDPOINT_URL, 'region_name': R2_REGION, 'addressing_style': 'path',
        'default_acl': None, 'querystring_auth': True, 'querystring_expire': 3600,
        'file_overwrite': False, 'signature_version': 's3v4'}}}
REST_FRAMEWORK = {'DEFAULT_AUTHENTICATION_CLASSES': ('authentication.academy_authentication.AcademyJWTAuthentication',),
    'DEFAULT_PERMISSION_CLASSES': ('rest_framework.permissions.IsAuthenticated',)}
SIMPLE_JWT = {'ACCESS_TOKEN_LIFETIME': timedelta(hours=2), 'REFRESH_TOKEN_LIFETIME': timedelta(days=7),
    'ROTATE_REFRESH_TOKENS': True, 'BLACKLIST_AFTER_ROTATION': True, 'CHECK_REVOKE_TOKEN': True, 'AUTH_HEADER_TYPES': ('Bearer',)}
AUTH_PASSWORD_VALIDATORS = [{'NAME': 'django.contrib.auth.password_validation.' + name} for name in (
    'UserAttributeSimilarityValidator', 'MinimumLengthValidator', 'CommonPasswordValidator', 'NumericPasswordValidator')]
LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'UTC'
USE_I18N = USE_TZ = True
STATIC_URL = 'static/'
STATIC_ROOT = Path(os.getenv('DJANGO_STATIC_ROOT', str(BASE_DIR / 'staticfiles')))
MEDIA_URL = '/media/'
MEDIA_ROOT = Path(os.getenv('DJANGO_MEDIA_ROOT', str(BASE_DIR / 'media')))
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'
LIVEKIT_URL = os.getenv('LIVEKIT_URL', '')
LIVEKIT_API_KEY = os.getenv('LIVEKIT_API_KEY', '')
LIVEKIT_API_SECRET = os.getenv('LIVEKIT_API_SECRET', '')
ACADEMY_ADMISSIONS_ENABLED = flag('ACADEMY_ADMISSIONS_ENABLED', True)
ACADEMY_PAID_ACTIVATION_ENABLED = flag('ACADEMY_PAID_ACTIVATION_ENABLED', True)
ACADEMY_FREE_ACTIVATION_ENABLED = flag('ACADEMY_FREE_ACTIVATION_ENABLED', True)
ACADEMY_PROFESSIONAL_ADMISSIONS_ENABLED = flag('ACADEMY_PROFESSIONAL_ADMISSIONS_ENABLED', True)
ACADEMY_PAYMENT_ROUTES = {'NIGERIA:NGN': ['PAYSTACK', 'FLUTTERWAVE'], 'AFRICA:USD': ['FLUTTERWAVE'], 'GLOBAL:USD': ['FLUTTERWAVE']}
from learning.payment_production_settings import ACADEMY_PAYMENT_SANDBOX_ENABLED, ACADEMY_LIVE_SETTLEMENT_ENABLED, ACADEMY_PAYMENT_RETURN_URL
if PRODUCTION:
    ACADEMY_LIVE_SETTLEMENT_ENABLED = flag('ACADEMY_ENABLE_LIVE_SETTLEMENT', True)
    ACADEMY_PAYMENT_SANDBOX_ENABLED = False
    ACADEMY_PAYMENT_RETURN_URL = os.getenv('ACADEMY_PAYMENT_RETURN_URL', FRONTEND_URL + '/academy/payment/callback')
FORM4_PRIVATE_FIXTURE_DIRECTORY = Path(os.getenv('FORM4_PRIVATE_FIXTURE_DIRECTORY', str(BASE_DIR / 'private_exam_fixtures/form4')))
FORM4_PRACTICAL_AUTO_GRADING = True
FORM3_PRACTICAL_AUTO_GRADING = True
FORM4_PYTHON_WORKER_VERIFIED = flag('FORM4_PYTHON_WORKER_VERIFIED', True)
FORM4A_ENTRANCE_WORKER_VERIFIED = flag('FORM4A_ENTRANCE_WORKER_VERIFIED', True)
FORM5A_ENTRANCE_WORKER_VERIFIED = flag('FORM5A_ENTRANCE_WORKER_VERIFIED', True)
FORM4_WEB_WORKER_VERIFIED = flag('FORM4_WEB_WORKER_VERIFIED', True)
FORM4_TOOLS_WORKER_VERIFIED = flag('FORM4_TOOLS_WORKER_VERIFIED', True)
ACADEMY_FRONTEND_PRACTICAL_ASSESSMENT_IDS = [int(x) for x in csv('ACADEMY_FRONTEND_PRACTICAL_ASSESSMENT_IDS', '2,3,4')]
ACADEMY_LEGACY_ENROLLMENT_IDS = frozenset(int(x) for x in csv('ACADEMY_LEGACY_ENROLLMENT_IDS', '' if PRODUCTION else ','.join(map(str, range(1,16)))))
ACADEMY_PROFESSIONAL_BILLING_ENABLED = False
ACADEMY_PROFESSIONAL_COMPLETION_ENABLED = False
ACADEMY_PROFESSIONAL_ASSESSMENTS_ENABLED = False
ACADEMY_PROFESSIONAL_LEARNING_ENABLED = False
ACADEMY_PROFESSIONAL_ACTIVATION_ENABLED = False
ACADEMY_PROFESSIONAL_FIXTURE_TEST_ENABLED = False
ACADEMY_PROFESSIONAL_SANDBOX_ENABLED = False
ACADEMY_PROFESSIONAL_PAYMENT_RETURN_URL = os.getenv('ACADEMY_PROFESSIONAL_PAYMENT_RETURN_URL', '')
ACADEMY_DOCUMENT_PRIVATE_ROOT = Path(os.getenv('ACADEMY_DOCUMENT_PRIVATE_ROOT', '/var/lib/abtech/private/branding' if PRODUCTION else str(Path.home() / 'Documents/ABtechnologies_private/branding')))
ACADEMY_DOCUMENT_LOGO_PATH = str(ACADEMY_DOCUMENT_PRIVATE_ROOT / 'academy_logo.png')
ACADEMY_DOCUMENT_CREST_PATH = str(ACADEMY_DOCUMENT_PRIVATE_ROOT / 'professional_crest.png')
ACADEMY_DOCUMENT_DIRECTOR_SIGNATURE_PATH = str(ACADEMY_DOCUMENT_PRIVATE_ROOT / 'director_signature.png')
ACADEMY_DOCUMENT_DOWNLOADS_ENABLED = False
ACADEMY_DOCUMENT_PDF_PREVIEWS_ENABLED = False
ACADEMY_DOCUMENT_RECEIPTS_ENABLED = False
ACADEMY_DOCUMENT_ID_CARDS_ENABLED = False
ACADEMY_DOCUMENT_OFFERS_ENABLED = False
ACADEMY_DOCUMENT_CONFIRMATIONS_ENABLED = flag('ACADEMY_DOCUMENT_CONFIRMATIONS_ENABLED', True)
ACADEMY_DOCUMENT_APPROVAL_ENABLED = flag('ACADEMY_DOCUMENT_APPROVAL_ENABLED', True)
ACADEMY_DOCUMENT_OFFICIAL_RENDERING_ENABLED = flag('ACADEMY_DOCUMENT_OFFICIAL_RENDERING_ENABLED', True)
ACADEMY_DOCUMENT_VERIFICATION_ENABLED = flag('ACADEMY_DOCUMENT_VERIFICATION_ENABLED', True)
ACADEMY_DOCUMENT_VERIFICATION_PAGE_URL = ACADEMY_PUBLIC_URL + '/verify-document'
ACADEMY_DOCUMENT_DIRECTOR_USER_IDS = tuple(int(x) for x in csv('ACADEMY_DOCUMENT_DIRECTOR_USER_IDS', '' if PRODUCTION else '15'))
ACADEMY_WELCOME_DIRECTOR_ID = int(os.getenv('ACADEMY_WELCOME_DIRECTOR_ID', '0' if PRODUCTION else '15')) or None
ACADEMY_WELCOME_DASHBOARD_URL = ACADEMY_PUBLIC_URL + '/portal/academy'
ACADEMY_WELCOME_START_AT = os.getenv('ACADEMY_WELCOME_START_AT', '' if PRODUCTION else '2026-12-01T18:09:29.406778+00:00')
ACADEMY_WELCOME_ENABLED = flag('ACADEMY_WELCOME_ENABLED', True)
ACADEMY_IDLE_LOCK_SECONDS = 15 * 60
ACADEMY_SESSION_MAX_AGE_SECONDS = 7 * 24 * 60 * 60

# FTA_ACADEMY_FINANCE_V1
if "academy_finance.apps.AcademyFinanceConfig" not in INSTALLED_APPS:
    INSTALLED_APPS = [
        *INSTALLED_APPS,
        "academy_finance.apps.AcademyFinanceConfig",
    ]

ACADEMY_FINANCE_ENABLED = False
ACADEMY_FINANCE_LIVE_PAYOUTS_ENABLED = False
ACADEMY_TRANSFER_TREASURY_GUARD = (
    "academy_finance.services.treasury.authorize_transfer"
)
ACADEMY_LIVE_PENDING_ACCOUNTING_ENABLED = True

ACADEMY_EARNING_RELEASE_GUARD = (
    "academy_finance.services.payment_clearance."
    "authorize_earning_release"
)

ACADEMY_TRANSFER_TREASURY_GUARD = (
    "academy_finance.services.treasury.authorize_transfer"
)
ACADEMY_SETTLEMENT_CONFIRMATION_ENABLED = True
ACADEMY_TRANSFER_TREASURY_GUARD = (
    "academy_finance.services.live_refund_protection."
    "authorize_protected_transfer"
)


# FTA_LOCAL_HOST_CONFIGURATION_V2
# Allow local development without weakening production security.
if DEBUG:
    ALLOWED_HOSTS = list(dict.fromkeys([
        *ALLOWED_HOSTS,
        "localhost",
        "127.0.0.1",
        "[::1]",
    ]))

# FTA_ADMIN_TEMPLATES_V1
from pathlib import Path as _FTAPath
for _fta_engine in TEMPLATES:
    if _fta_engine["BACKEND"].endswith("DjangoTemplates"):
        _fta_engine["DIRS"] = [str(_FTAPath(BASE_DIR) / "fta_admin_templates"), *list(_fta_engine.get("DIRS", []))]

# AB_MEDIA_STUDIO_SETTINGS_V1
from pathlib import Path as MediaStudioPath

if "media_studio.apps.MediaStudioConfig" not in INSTALLED_APPS:
    INSTALLED_APPS += [
        "media_studio.apps.MediaStudioConfig",
    ]

MEDIA_STUDIO_ROOT = (
    MediaStudioPath(BASE_DIR) / "private_media_studio"
)

MEDIA_STUDIO_MAX_UPLOAD_BYTES = 2 * 1024 * 1024 * 1024
MEDIA_STUDIO_MAX_DURATION_SECONDS = 7200
MEDIA_STUDIO_MAX_CONCURRENT_JOBS = 2
MEDIA_STUDIO_MAX_CONCURRENT_EXPORTS = 1
MEDIA_STUDIO_TEMP_RETENTION_SECONDS = 3600

# MEDIA_STUDIO_EDUCATIONAL_AI_V1

import os as _media_studio_os

MEDIA_STUDIO_GEMINI_MODEL = _media_studio_os.environ.get(
    "MEDIA_STUDIO_GEMINI_MODEL",
    "gemini-3.8-flash",
)


# MEDIA_STUDIO_CSRF_ORIGINS_V1

if DEBUG:
    CSRF_TRUSTED_ORIGINS = list(dict.fromkeys([
        *globals().get("CSRF_TRUSTED_ORIGINS", []),
        "http://127.0.0.1:5178",
        "http://localhost:5178",
    ]))


# Media Studio production access
if not DEBUG:
    ALLOWED_HOSTS = list(dict.fromkeys([
        *ALLOWED_HOSTS,
        "media.abtechbridge.com",
    ]))

    CSRF_TRUSTED_ORIGINS = list(dict.fromkeys([
        *globals().get("CSRF_TRUSTED_ORIGINS", []),
        "https://media.abtechbridge.com",
    ]))

MEDIA_STUDIO_PUBLICATION_ENABLED = False
MEDIA_STUDIO_PROFESSIONAL_PUBLICATION_ENABLED = False


# FTA_DEPLOYMENT_PROFILE_V1
from ABtechnologies.deployment_profile import apply_deployment_profile as _fta_apply_profile
_fta_apply_profile(globals(), "base")
