from .settings import *

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db_payment_integration_test.sqlite3",
    }
}

DEBUG = True

ACADEMY_PAYMENT_SANDBOX_ENABLED = True
ACADEMY_LIVE_SETTLEMENT_ENABLED = False
ACADEMY_PAID_FIXTURE_TEST_ENABLED = False

EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
