from __future__ import annotations

import json
import time
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from .analysis import Candle


EXCHANGES = ("binance", "bybit")
INTERVALS = {"1m", "5m", "15m", "30m", "1h", "4h", "1d"}
INTERVAL_MS = {
    "1m": 60_000,
    "5m": 300_000,
    "15m": 900_000,
    "30m": 1_800_000,
    "1h": 3_600_000,
    "4h": 14_400_000,
    "1d": 86_400_000,
}


def fetch_candles(exchange: str, symbol: str, interval: str, limit: int = 100) -> list[Candle]:
    exchange = exchange.lower()
    symbol = symbol.upper()
    if exchange not in EXCHANGES:
        raise ValueError(f"Unsupported exchange. Choose one of: {', '.join(EXCHANGES)}")
    if not symbol.isalnum() or not 5 <= len(symbol) <= 20:
        raise ValueError("Symbol must contain 5-20 letters or digits")
    if interval not in INTERVALS:
        raise ValueError(f"Unsupported interval. Choose one of: {', '.join(sorted(INTERVALS))}")
    if not 26 <= limit <= 500:
        raise ValueError("Limit must be between 26 and 500")

    if exchange == "binance":
        query = urlencode({"symbol": symbol, "interval": interval, "limit": limit})
        url = f"https://api.binance.com/api/v3/klines?{query}"
        payload = _get_json(url)
        if not isinstance(payload, list):
            raise RuntimeError("Exchange returned an invalid candle response")
        candles = [
            Candle(int(row[0]), float(row[1]), float(row[2]), float(row[3]), float(row[4]), float(row[5]))
            for row in payload
        ]
    else:
        bybit_interval = {
            "1h": "60",
            "4h": "240",
            "1d": "D",
        }.get(interval, interval[:-1] if interval.endswith("m") else interval)
        query = urlencode(
            {"category": "spot", "symbol": symbol, "interval": bybit_interval, "limit": limit}
        )
        payload = _get_json(f"https://api.bybit.com/v5/market/kline?{query}")
        if not isinstance(payload, dict) or payload.get("retCode") != 0:
            raise RuntimeError("Exchange rejected the market data request")
        result = payload.get("result")
        if not isinstance(result, dict) or not isinstance(result.get("list"), list):
            raise RuntimeError("Exchange returned an invalid candle response")
        rows = result["list"]
        candles = [
            Candle(int(row[0]), float(row[1]), float(row[2]), float(row[3]), float(row[4]), float(row[5]))
            for row in reversed(rows)
        ]

    latest_closed_open_time = int(time.time() * 1000) - INTERVAL_MS[interval]
    return [candle for candle in candles if candle.timestamp <= latest_closed_open_time]


def _get_json(url: str) -> object:
    request = Request(url, headers={"User-Agent": "Aigent/0.1"})
    with urlopen(request, timeout=10) as response:
        if response.status != 200:
            raise RuntimeError(f"Market data provider returned HTTP {response.status}")
        return json.load(response)
