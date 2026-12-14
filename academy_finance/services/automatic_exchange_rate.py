"""Automatic USD-to-NGN reference exchange rates."""

import time
from decimal import Decimal, InvalidOperation

import requests

from django.core.cache import cache
from .ledger import FinanceError

URL = "https://open.er-api.com/v6/latest/USD"

SOURCE = "ExchangeRate-API"
CACHE_KEY = "fta:exchange-rate:usd-ngn:v1"
RETRY_KEY = CACHE_KEY + ":retry"

REFRESH_SECONDS = 3600
MAX_RATE_AGE = 26 * 3600
RETRY_SECONDS = 60


def validate_rate(value):
    try:
        rate = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        raise FinanceError("Invalid provider exchange rate.")

    if not rate.is_finite() or not 0 < rate <= 100000:
        raise FinanceError("Invalid provider exchange rate.")

    return rate


def valid_snapshot(snapshot, now):
    if not isinstance(snapshot, dict):
        return False

    try:
        validate_rate(snapshot["rate"])

        updated = snapshot["updated_at"]
        fetched = snapshot["fetched_at"]

        return (
            snapshot["source"] == SOURCE
            and type(updated) is int
            and type(fetched) is int
            and 0 <= now - updated <= MAX_RATE_AGE
            and 0 <= now - fetched
        )

    except (KeyError, TypeError, ValueError, FinanceError):
        return False


def fetch_exchange_rate():
    response = requests.get(
        URL,
        timeout=(5, 15),
        allow_redirects=False,
    )

    response.raise_for_status()

    if response.status_code != 200:
        raise FinanceError("Exchange rate provider unavailable.")

    data = response.json(parse_float=Decimal)

    if not isinstance(data, dict):
        raise FinanceError("Invalid exchange rate response.")

    if data.get("result") != "success" or data.get("base_code") != "USD":
        raise FinanceError("Invalid exchange rate response.")

    rate = validate_rate(data["rates"]["NGN"])
    updated = data["time_last_update_unix"]
    now = int(time.time())

    snapshot = {
        "rate": str(rate),
        "source": SOURCE,
        "updated_at": updated,
        "fetched_at": now,
    }

    if not valid_snapshot(snapshot, now):
        raise FinanceError("Exchange rate is expired or invalid.")

    return snapshot


def get_exchange_rate():
    now = int(time.time())
    cached = cache.get(CACHE_KEY)
    valid = valid_snapshot(cached, now)

    if valid and now - cached["fetched_at"] < REFRESH_SECONDS:
        return cached

    if cache.get(RETRY_KEY):
        if valid:
            return cached

        raise FinanceError(
            "Exchange rate temporarily unavailable. Please try again."
        )

    try:
        snapshot = fetch_exchange_rate()

        if valid and snapshot["updated_at"] < cached["updated_at"]:
            raise FinanceError("Provider returned an older exchange rate.")

        cache.set(CACHE_KEY, snapshot, timeout=MAX_RATE_AGE)
        cache.delete(RETRY_KEY)

        return snapshot

    except (
        requests.RequestException,
        FinanceError,
        KeyError,
        TypeError,
        ValueError,
        InvalidOperation,
    ):
        cache.set(RETRY_KEY, True, timeout=RETRY_SECONDS)

        if valid_snapshot(cached, int(time.time())):
            return cached

        raise FinanceError(
            "A current exchange rate is unavailable. "
            "Currency conversion is temporarily suspended."
        )
