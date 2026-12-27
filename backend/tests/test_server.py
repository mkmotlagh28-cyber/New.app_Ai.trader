import json
import threading
import unittest
from http.server import ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.request import urlopen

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


if __name__ == "__main__":
    unittest.main()
