import time
from unittest.mock import patch

import requests

from django.core.cache import cache
from django.test import SimpleTestCase, override_settings

from academy_finance.services import automatic_exchange_rate as fx
from academy_finance.services.ledger import FinanceError
from academy_finance.services.wallet_conversion import rate


class AutomaticExchangeRateTests(SimpleTestCase):

    def setUp(self):
        cache.delete_many([fx.CACHE_KEY, fx.RETRY_KEY])

    def tearDown(self):
        cache.delete_many([fx.CACHE_KEY, fx.RETRY_KEY])

    def snapshot(self, rate="1377.432163", age=0, fetched_age=0):
        now = int(time.time())

        return {
            "rate": rate,
            "source": fx.SOURCE,
            "updated_at": now - age,
            "fetched_at": now - fetched_age,
        }

    @patch.object(fx, "fetch_exchange_rate")
    def test_automatic_fetch(self, fetch):
        fetch.return_value = self.snapshot()

        self.assertEqual(
            fx.get_exchange_rate()["rate"],
            "1377.432163"
        )

        fetch.assert_called_once()

    @patch.object(fx, "fetch_exchange_rate")
    def test_cached_rate(self, fetch):
        cache.set(fx.CACHE_KEY, self.snapshot(), 3600)

        self.assertEqual(
            fx.get_exchange_rate()["rate"],
            "1377.432163"
        )

        fetch.assert_not_called()

    @patch.object(fx, "fetch_exchange_rate")
    def test_provider_failure_valid_cache(self, fetch):
        cache.set(
            fx.CACHE_KEY,
            self.snapshot(age=7200, fetched_age=7200),
            fx.MAX_RATE_AGE
        )

        fetch.side_effect = requests.ConnectionError()

        self.assertEqual(
            fx.get_exchange_rate()["rate"],
            "1377.432163"
        )

    @patch.object(fx, "fetch_exchange_rate")
    def test_expired_rate_rejected(self, fetch):
        cache.set(
            fx.CACHE_KEY,
            self.snapshot(
                age=fx.MAX_RATE_AGE + 100,
                fetched_age=7200
            ),
            3600
        )

        fetch.side_effect = requests.ConnectionError()

        with self.assertRaises(FinanceError):
            fx.get_exchange_rate()

    @patch.object(fx, "fetch_exchange_rate")
    def test_provider_failure_without_cache(self, fetch):
        fetch.side_effect = requests.ConnectionError()

        with self.assertRaises(FinanceError):
            fx.get_exchange_rate()

    def test_invalid_rates(self):
        for value in ("0", "-1", "NaN", "Infinity", "100001", "bad"):
            with self.subTest(value=value):
                with self.assertRaises(FinanceError):
                    fx.validate_rate(value)

    @override_settings(
        ACADEMY_INTERNAL_FX_ENABLED=True,
        ACADEMY_INTERNAL_FX_RATE="1350"
    )
    @patch.object(fx, "fetch_exchange_rate")
    def test_manual_rate_not_used(self, fetch):
        fetch.side_effect = requests.ConnectionError()

        with self.assertRaises(FinanceError):
            rate()

    @override_settings(ACADEMY_INTERNAL_FX_ENABLED=False)
    def test_disabled_conversion(self):
        with self.assertRaises(FinanceError):
            rate()
