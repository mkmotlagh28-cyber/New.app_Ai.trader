from __future__ import annotations

import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from .analysis import analyze
from .markets import fetch_candles

MAX_BODY_BYTES = 16_384


class ApiHandler(BaseHTTPRequestHandler):
    server_version = "AigentAPI/0.1"

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/health":
            self._send(200, {"status": "ok", "trading": "disabled"})
            return
        if parsed.path not in ("/api/signals", "/api/market/candles"):
            self._send(404, {"error": "Not found"})
            return

        query = parse_qs(parsed.query)
        exchange = query.get("exchange", ["binance"])[0].lower()
        symbol = query.get("symbol", ["BTCUSDT"])[0].upper()
        interval = query.get("interval", ["15m"])[0]
        limit = self._integer(query.get("limit", ["100"])[0], "limit")
        try:
            candles = fetch_candles(exchange, symbol, interval, limit)
            if parsed.path == "/api/market/candles":
                self._send(200, {"symbol": symbol, "exchange": exchange, "interval": interval,
                                 "candles": [candle.__dict__ for candle in candles]})
            else:
                self._send(200, analyze(candles, symbol, exchange, interval))
        except ValueError as error:
            self._send(400, {"error": str(error)})
        except (OSError, RuntimeError) as error:
            self._send(502, {"error": f"Market data unavailable: {error}"})

    def do_POST(self) -> None:
        if urlparse(self.path).path != "/api/chat":
            self._send(404, {"error": "Not found"})
            return
        try:
            length = self._integer(self.headers.get("Content-Length", "0"), "content length")
            if not 0 < length <= MAX_BODY_BYTES:
                self._send(413, {"error": "Request body must be between 1 and 16384 bytes"})
                return
            payload = json.loads(self.rfile.read(length))
            message = payload.get("message", "") if isinstance(payload, dict) else ""
            if not isinstance(message, str) or not message.strip() or len(message) > 4000:
                self._send(400, {"error": "Message must be a non-empty string up to 4000 characters"})
                return
            self._send(200, {
                "reply": (
                    "I can explain signals and app controls. Analysis is rule-based in this build; "
                    "no live orders are sent. For a market signal, select a symbol and timeframe "
                    "in the dashboard. This is not financial advice."
                )
            })
        except (ValueError, json.JSONDecodeError):
            self._send(400, {"error": "Invalid JSON request"})

    def _send(self, status: int, payload: dict) -> None:
        encoded = json.dumps(payload, separators=(",", ":")).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(encoded)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(encoded)

    @staticmethod
    def _integer(value: str, name: str) -> int:
        try:
            return int(value)
        except (TypeError, ValueError) as error:
            raise ValueError(f"{name} must be an integer") from error

    def log_message(self, format: str, *args: object) -> None:
        if os.environ.get("AIGENT_ACCESS_LOG") == "1":
            super().log_message(format, *args)


def main() -> None:
    host = os.environ.get("AIGENT_HOST", "127.0.0.1")
    port = int(os.environ.get("AIGENT_PORT", "8765"))
    server = ThreadingHTTPServer((host, port), ApiHandler)
    print(f"Aigent API listening on http://{host}:{port}")
    server.serve_forever()


if __name__ == "__main__":
    main()
