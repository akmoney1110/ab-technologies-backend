import os
from pathlib import Path
from dotenv import dotenv_values

BASE_DIR = Path(__file__).resolve().parent.parent

ENV_FILE = BASE_DIR / ".env"
ENV_VALUES = dotenv_values(ENV_FILE)


def payment_setting(name, default=""):
    # Explicit Academy configuration in .env takes priority.
    value = ENV_VALUES.get(name)

    if value is not None:
        return value.strip()

    return os.getenv(name, default).strip()


ACADEMY_PAYMENT_MODE = payment_setting(
    "ACADEMY_PAYMENT_MODE", "TEST"
).upper()

ACADEMY_PAYMENT_SANDBOX_ENABLED = (
    ACADEMY_PAYMENT_MODE != "LIVE"
)

ACADEMY_LIVE_SETTLEMENT_ENABLED = (
    not ACADEMY_PAYMENT_SANDBOX_ENABLED
    and payment_setting(
        "ACADEMY_ENABLE_LIVE_SETTLEMENT", "NO"
    ).upper() == "YES"
)

ACADEMY_PAYMENT_RETURN_URL = payment_setting(
    "ACADEMY_PAYMENT_RETURN_URL",
    "http://localhost:5173/academy/payment/callback"
    if ACADEMY_PAYMENT_SANDBOX_ENABLED
    else ""
)
