from __future__ import annotations

import json
import hmac
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import ccxt

from .analysis import analyze
from .backtest import backtest
from .exchanges import (
    CONNECTION_MARKET_TYPES,
    SUPPORTED_EXCHANGES,
    check_read_only_credentials,
    create_exchange,
)
from .gemini import GeminiUnavailable, analyze_team, chat_reply, manage_consensus
from .markets import fetch_candles
from .security import CredentialStore

MAX_BODY_BYTES = 16_384


class ApiHandler(BaseHTTPRequestHandler):
    server_version = "AigentAPI/0.1"

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/health":
            self._send(200, {"status": "ok", "trading": "disabled"})
            return
        if parsed.path == "/api/exchanges":
            if not self._authorized():
                self._send(401, {"error": "Authentication required"})
                return
            try:
                self._send(200, {"connections": self._credential_store().list()})
            except RuntimeError as error:
                self._send(503, {"error": str(error)})
            return
        if parsed.path == "/api/exchanges/balance":
            if not self._authorized():
                self._send(401, {"error": "Authentication required"})
                return
            query = parse_qs(parsed.query)
            exchange_id = query.get("exchange", [""])[0].lower()
            market_type = query.get("market_type", [""])[0].lower()
            if (
                exchange_id not in SUPPORTED_EXCHANGES
                or market_type not in CONNECTION_MARKET_TYPES.get(exchange_id, set())
            ):
                self._send(400, {"error": "Unsupported exchange or market type"})
                return
            try:
                credentials = self._credential_store().get(exchange_id, market_type)
                if credentials is None:
                    self._send(404, {"error": "Exchange connection was not found"})
                    return
                exchange = create_exchange(
                    exchange_id,
                    market_type,
                    credentials["api_key"],
                    credentials["secret"],
                )
                try:
                    balance = exchange.fetch_balance()
                    totals = balance.get("total", {})
                    self._send(200, {
                        "exchange": exchange_id,
                        "market_type": market_type,
                        "permission": "read-only",
                        "balances": {
                            asset: amount
                            for asset, amount in totals.items()
                            if isinstance(amount, (int, float)) and amount != 0
                        },
                    })
                finally:
                    close = getattr(exchange, "close", None)
                    if callable(close):
                        close()
            except ccxt.BaseError:
                self._send(502, {"error": "Exchange balance request failed"})
            except (KeyError, RuntimeError):
                self._send(503, {"error": "Stored exchange connection is unavailable"})
            return
        if parsed.path == "/api/status":
            self._send(200, {
                "ai_provider": "Gemini",
                "ai_configured": bool(os.environ.get("GEMINI_API_KEY", "").strip()),
                "supported_exchanges": [
                    {
                        "id": exchange,
                        "market_types": sorted(CONNECTION_MARKET_TYPES[exchange]),
                    }
                    for exchange in SUPPORTED_EXCHANGES
                ],
                "unsupported_exchanges": [{"id": "btcc", "reason": "No verified adapter"}],
                "trading": "disabled",
            })
            return
        if parsed.path not in ("/api/signals", "/api/market/candles", "/api/backtest"):
            self._send(404, {"error": "Not found"})
            return
        if (
            parsed.path == "/api/signals"
            and os.environ.get("GEMINI_API_KEY", "").strip()
            and not self._authorized()
        ):
            self._send(401, {"error": "Authentication required"})
            return

        query = parse_qs(parsed.query)
        exchange = query.get("exchange", ["binance"])[0].lower()
        symbol = query.get("symbol", ["BTCUSDT"])[0].upper()
        interval = query.get("interval", ["15m"])[0]
        market_type = query.get("market_type", ["spot"])[0].lower()
        try:
            limit = self._integer(query.get("limit", ["100"])[0], "limit")
            candles = fetch_candles(exchange, symbol, interval, limit, market_type)
            if parsed.path == "/api/backtest":
                fee_bps = self._float(query.get("fee_bps", ["5"])[0], "fee_bps")
                result = backtest(candles, fee_bps)
                self._send(200, {
                    "symbol": symbol,
                    "exchange": exchange,
                    "market_type": market_type,
                    "interval": interval,
                    **result,
                })
                return
            if parsed.path == "/api/market/candles":
                self._send(200, {
                    "symbol": symbol,
                    "exchange": exchange,
                    "interval": interval,
                    "market_type": market_type,
                    "candles": [candle.__dict__ for candle in candles],
                })
            else:
                snapshot = {
                    "symbol": symbol,
                    "exchange": exchange,
                    "market_type": market_type,
                    "interval": interval,
                    "price": candles[-1].close,
                    "indicators": {},
                }
                result = analyze(candles, symbol, exchange, interval, market_type)
                ai_team = None
                ai_manager = None
                if os.environ.get("GEMINI_API_KEY", "").strip():
                    snapshot["indicators"] = result["indicators"]
                    ai_team = analyze_team(snapshot)
                    ai_manager = manage_consensus(ai_team)
                self._send(
                    200,
                    analyze(
                        candles,
                        symbol,
                        exchange,
                        interval,
                        market_type,
                        ai_team=ai_team,
                        ai_manager=ai_manager,
                    ),
                )
        except ValueError as error:
            self._send(400, {"error": str(error)})
        except (OSError, RuntimeError) as error:
            self._send(502, {"error": f"Market data unavailable: {error}"})

    def do_POST(self) -> None:
        path = urlparse(self.path).path
        if path == "/api/exchanges/connect":
            self._connect_exchange()
            return
        if path != "/api/chat":
            self._send(404, {"error": "Not found"})
            return
        if not self._authorized():
            self._send(401, {"error": "Authentication required"})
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
            try:
                reply = chat_reply(message)
            except GeminiUnavailable as error:
                self._send(503, {"error": str(error)})
                return
            self._send(200, {"reply": reply})
        except (ValueError, json.JSONDecodeError):
            self._send(400, {"error": "Invalid JSON request"})

    def do_DELETE(self) -> None:
        path = urlparse(self.path)
        if path.path != "/api/exchanges":
            self._send(404, {"error": "Not found"})
            return
        if not self._authorized():
            self._send(401, {"error": "Authentication required"})
            return
        query = parse_qs(path.query)
        exchange = query.get("exchange", [""])[0].lower()
        market_type = query.get("market_type", [""])[0].lower()
        if (
            exchange not in SUPPORTED_EXCHANGES
            or market_type not in CONNECTION_MARKET_TYPES.get(exchange, set())
        ):
            self._send(400, {"error": "Unsupported exchange or market type"})
            return
        try:
            deleted = self._credential_store().delete(exchange, market_type)
            self._send(200, {"deleted": deleted})
        except RuntimeError as error:
            self._send(503, {"error": str(error)})

    def _connect_exchange(self) -> None:
        if not self._authorized():
            self._send(401, {"error": "Authentication required"})
            return
        if not self._secure_transport():
            self._send(400, {"error": "Exchange credentials may only be sent over HTTPS"})
            return
        try:
            payload = self._read_json()
            exchange_value = payload.get("exchange", "")
            market_value = payload.get("market_type", "")
            if not isinstance(exchange_value, str) or not isinstance(market_value, str):
                raise ValueError("Exchange and market type must be strings")
            exchange = exchange_value.lower()
            market_type = market_value.lower()
            api_key = payload.get("api_key", "")
            secret = payload.get("secret", "")
            if exchange == "btcc":
                raise ValueError("BTCC is not currently supported by the verified exchange adapter")
            if (
                exchange not in SUPPORTED_EXCHANGES
                or market_type not in CONNECTION_MARKET_TYPES.get(exchange, set())
            ):
                raise ValueError("Unsupported exchange or market type for read-only connection")
            if (
                not isinstance(api_key, str)
                or not isinstance(secret, str)
                or not api_key.strip()
                or not secret.strip()
                or len(api_key) > 512
                or len(secret) > 512
            ):
                raise ValueError("API key and secret are required")

            check_read_only_credentials(exchange, market_type, api_key, secret)
            self._credential_store().save(exchange, market_type, api_key, secret)
            self._send(200, {
                "connected": True,
                "exchange": exchange,
                "market_type": market_type,
                "permission": "read-only",
                "trading": "disabled",
            })
        except ValueError as error:
            self._send(400, {"error": str(error)})
        except RuntimeError as error:
            self._send(503, {"error": str(error)})

    def _read_json(self) -> dict:
        length = self._integer(self.headers.get("Content-Length", "0"), "content length")
        if not 0 < length <= MAX_BODY_BYTES:
            raise ValueError(f"Request body must be between 1 and {MAX_BODY_BYTES} bytes")
        payload = json.loads(self.rfile.read(length))
        if not isinstance(payload, dict):
            raise ValueError("JSON request must be an object")
        return payload

    def _authorized(self) -> bool:
        expected = os.environ.get("AIGENT_ACCESS_TOKEN", "")
        supplied = self.headers.get("Authorization", "")
        if (
            len(expected) < 32
            or not supplied.startswith("Bearer ")
            or not self._secure_transport()
        ):
            return False
        return hmac.compare_digest(supplied[7:], expected)

    def _secure_transport(self) -> bool:
        if self.client_address[0] in {"127.0.0.1", "::1"}:
            return True
        return self.headers.get("X-Forwarded-Proto", "").lower() == "https"

    @staticmethod
    def _credential_store() -> CredentialStore:
        return CredentialStore()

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

    @staticmethod
    def _float(value: str, name: str) -> float:
        try:
            return float(value)
        except (TypeError, ValueError) as error:
            raise ValueError(f"{name} must be a number") from error

    def log_message(self, format: str, *args: object) -> None:
        if os.environ.get("AIGENT_ACCESS_LOG") == "1":
            super().log_message(format, *args)


def main() -> None:
    host = os.environ.get("AIGENT_HOST", "127.0.0.1")
    port = int(os.environ.get("AIGENT_PORT", "8765"))
    if len(os.environ.get("AIGENT_ACCESS_TOKEN", "")) < 32:
        raise RuntimeError("Set a random AIGENT_ACCESS_TOKEN of at least 32 characters")
    CredentialStore()
    server = ThreadingHTTPServer((host, port), ApiHandler)
    print(f"Aigent API listening on http://{host}:{port}")
    server.serve_forever()


if __name__ == "__main__":
    main()
