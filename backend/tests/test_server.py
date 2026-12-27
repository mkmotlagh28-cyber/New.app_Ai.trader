import json
import os
import threading
import unittest
from http.server import ThreadingHTTPServer
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from ai_trader.analysis import Candle
from ai_trader.server import ApiHandler


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), ApiHandler)
        self.thread = threading.Thread(target=self.server.serve_forever)
        self.thread.start()
        self.base_url = f"http://127.0.0.1:{self.server.server_port}"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()

    def test_health_reports_live_trading_disabled(self):
        with urlopen(f"{self.base_url}/health") as response:
            payload = json.load(response)
        self.assertEqual(payload, {"status": "ok", "trading": "disabled"})

    def test_invalid_exchange_is_rejected_without_market_request(self):
        with self.assertRaises(HTTPError) as raised:
            urlopen(f"{self.base_url}/api/signals?exchange=unknown")
        self.assertEqual(raised.exception.code, 400)
        payload = json.loads(raised.exception.read())
        self.assertIn("Unsupported exchange", payload["error"])

    @patch("ai_trader.server.fetch_candles")
    def test_backtest_route_returns_metadata_and_simulation_results(self, fetch):
        fetch.return_value = [
            Candle(index, 100 + index, 102 + index, 99 + index, 101 + index, 10)
            for index in range(40)
        ]
        with urlopen(
            f"{self.base_url}/api/backtest?symbol=BTCUSDT&exchange=binance"
            "&market_type=spot&interval=15m&fee_bps=5"
        ) as response:
            payload = json.load(response)

        self.assertEqual(payload["symbol"], "BTCUSDT")
        self.assertEqual(payload["exchange"], "binance")
        self.assertEqual(payload["market_type"], "spot")
        self.assertGreater(payload["signals"], 0)
        fetch.assert_called_once_with("binance", "BTCUSDT", "15m", 100, "spot")

    def test_backtest_route_rejects_invalid_fee_assumption(self):
        with patch("ai_trader.server.fetch_candles") as fetch:
            fetch.return_value = [
                Candle(index, 100, 102, 99, 101, 10)
                for index in range(40)
            ]
            with self.assertRaises(HTTPError) as raised:
                urlopen(f"{self.base_url}/api/backtest?fee_bps=101")
        self.assertEqual(raised.exception.code, 400)
        self.assertIn("Fee assumption", json.loads(raised.exception.read())["error"])

    def test_connections_require_bearer_authentication(self):
        with patch.dict(os.environ, {"AIGENT_ACCESS_TOKEN": "a" * 40}):
            with self.assertRaises(HTTPError) as raised:
                urlopen(f"{self.base_url}/api/exchanges")
        self.assertEqual(raised.exception.code, 401)

    def test_authenticated_requests_reject_insecure_external_transport(self):
        request = Request(
            f"{self.base_url}/api/exchanges",
            headers={"Authorization": f"Bearer {'a' * 40}"},
        )
        with patch.dict(os.environ, {"AIGENT_ACCESS_TOKEN": "a" * 40}):
            with patch.object(ApiHandler, "_secure_transport", return_value=False):
                with self.assertRaises(HTTPError) as raised:
                    urlopen(request)
        self.assertEqual(raised.exception.code, 401)

    def test_chat_requires_bearer_authentication(self):
        request = Request(
            f"{self.base_url}/api/chat",
            data=b'{"message":"Hello"}',
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with patch.dict(os.environ, {"AIGENT_ACCESS_TOKEN": "a" * 40}):
            with self.assertRaises(HTTPError) as raised:
                urlopen(request)
        self.assertEqual(raised.exception.code, 401)

    @patch("ai_trader.server.check_read_only_credentials")
    @patch("ai_trader.server.ApiHandler._credential_store")
    def test_exchange_connection_is_checked_and_encrypted(self, store_factory, check):
        store = store_factory.return_value
        request = Request(
            f"{self.base_url}/api/exchanges/connect",
            data=json.dumps({
                "exchange": "lbank",
                "market_type": "spot",
                "api_key": "test-key",
                "secret": "test-secret",
            }).encode(),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {'a' * 40}",
            },
            method="POST",
        )
        with patch.dict(os.environ, {"AIGENT_ACCESS_TOKEN": "a" * 40}):
            with urlopen(request) as response:
                payload = json.load(response)
        check.assert_called_once_with("lbank", "spot", "test-key", "test-secret")
        store.save.assert_called_once_with("lbank", "spot", "test-key", "test-secret")
        self.assertEqual(payload["permission"], "read-only")
        self.assertEqual(payload["trading"], "disabled")

    @patch("ai_trader.server.check_read_only_credentials")
    def test_lbank_swap_connection_is_rejected(self, check):
        request = Request(
            f"{self.base_url}/api/exchanges/connect",
            data=json.dumps({
                "exchange": "lbank",
                "market_type": "swap",
                "api_key": "test-key",
                "secret": "test-secret",
            }).encode(),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {'a' * 40}",
            },
            method="POST",
        )
        with patch.dict(os.environ, {"AIGENT_ACCESS_TOKEN": "a" * 40}):
            with self.assertRaises(HTTPError) as raised:
                urlopen(request)
        self.assertEqual(raised.exception.code, 400)
        self.assertIn("Unsupported exchange or market type", raised.exception.read().decode())
        check.assert_not_called()

    @patch("ai_trader.server.check_read_only_credentials")
    def test_btcc_connection_is_rejected_before_credentials_are_checked(self, check):
        request = Request(
            f"{self.base_url}/api/exchanges/connect",
            data=json.dumps({
                "exchange": "btcc",
                "market_type": "swap",
                "api_key": "test-key",
                "secret": "test-secret",
            }).encode(),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {'a' * 40}",
            },
            method="POST",
        )
        with patch.dict(os.environ, {"AIGENT_ACCESS_TOKEN": "a" * 40}):
            with self.assertRaises(HTTPError) as raised:
                urlopen(request)
        self.assertEqual(raised.exception.code, 400)
        check.assert_not_called()

    @patch("ai_trader.server.check_read_only_credentials")
    def test_external_http_connection_is_rejected(self, check):
        request = Request(
            f"{self.base_url}/api/exchanges/connect",
            data=b'{}',
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {'a' * 40}",
            },
            method="POST",
        )
        with patch.dict(os.environ, {"AIGENT_ACCESS_TOKEN": "a" * 40}):
            with patch.object(ApiHandler, "_secure_transport", return_value=False):
                with self.assertRaises(HTTPError) as raised:
                    urlopen(request)
        self.assertEqual(raised.exception.code, 401)
        check.assert_not_called()


if __name__ == "__main__":
    unittest.main()
