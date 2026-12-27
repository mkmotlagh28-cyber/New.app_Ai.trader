import unittest
from unittest.mock import patch

import ccxt

from ai_trader.exchanges import check_read_only_credentials, create_exchange


class ExchangeAdapterTests(unittest.TestCase):
    def test_btcc_is_rejected_without_fabricated_adapter(self):
        with self.assertRaisesRegex(ValueError, "BTCC is not currently supported"):
            create_exchange("btcc", "spot")

    def test_unknown_market_type_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "Market type must be spot or swap"):
            create_exchange("binance", "future")

    def test_lbank_swap_credential_connection_is_not_advertised_as_supported(self):
        with self.assertRaisesRegex(ValueError, "support spot only"):
            create_exchange("lbank", "swap", "api-key", "secret")

    def test_exchange_uses_rate_limits_and_market_type(self):
        exchange_object = unittest.mock.Mock()
        adapter = unittest.mock.Mock(return_value=exchange_object)
        with patch.dict("ai_trader.exchanges.SUPPORTED_EXCHANGES", {"binance": adapter}):
            result = create_exchange("binance", "swap", "api-key", "secret")
        self.assertIs(result, exchange_object)
        self.assertEqual(result.apiKey, "api-key")
        self.assertEqual(result.secret, "secret")
        adapter.assert_called_once_with({
            "enableRateLimit": True,
            "timeout": 10_000,
            "options": {"defaultType": "swap"},
        })

    @patch("ai_trader.exchanges.create_exchange")
    def test_read_only_credential_check_only_fetches_balance(self, create):
        exchange = unittest.mock.Mock()
        create.return_value = exchange
        check_read_only_credentials("binance", "spot", "key", "secret")
        create.assert_called_once_with("binance", "spot", "key", "secret")
        exchange.fetch_balance.assert_called_once_with()
        exchange.create_order.assert_not_called()
        exchange.close.assert_called_once_with()

    @patch("ai_trader.exchanges.create_exchange")
    def test_invalid_key_returns_safe_error_and_closes(self, create):
        exchange = unittest.mock.Mock()
        exchange.fetch_balance.side_effect = ccxt.AuthenticationError("secret not echoed")
        create.return_value = exchange
        with self.assertRaisesRegex(ValueError, "Could not verify credentials"):
            check_read_only_credentials("binance", "spot", "key", "secret")
        exchange.close.assert_called_once_with()


if __name__ == "__main__":
    unittest.main()
