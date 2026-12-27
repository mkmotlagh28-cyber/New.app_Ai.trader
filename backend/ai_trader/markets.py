from __future__ import annotations

import time

import ccxt

from .analysis import Candle
from .exchanges import MARKET_TYPES, SUPPORTED_EXCHANGES, create_exchange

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


def fetch_candles(
    exchange_id: str,
    symbol: str,
    interval: str,
    limit: int = 100,
    market_type: str = "spot",
) -> list[Candle]:
    exchange_id = exchange_id.lower()
    symbol = symbol.upper()
    if exchange_id not in SUPPORTED_EXCHANGES:
        if exchange_id == "btcc":
            raise ValueError("BTCC is not currently supported by the verified exchange adapter")
        raise ValueError(f"Unsupported exchange. Choose one of: {', '.join(SUPPORTED_EXCHANGES)}")
    if not symbol.isalnum() or not 5 <= len(symbol) <= 20:
        raise ValueError("Symbol must contain 5-20 letters or digits")
    if interval not in INTERVALS:
        raise ValueError(f"Unsupported interval. Choose one of: {', '.join(sorted(INTERVALS))}")
    if market_type not in MARKET_TYPES:
        raise ValueError("Market type must be spot or swap")
    if not 26 <= limit <= 500:
        raise ValueError("Limit must be between 26 and 500")

    exchange = create_exchange(exchange_id, market_type)
    try:
        markets = exchange.load_markets()
        market = next(
            (
                item for item in markets.values()
                if _normalize_symbol(item.get("id", "")) == symbol
                and item.get(market_type) is True
            ),
            None,
        )
        if market is None:
            raise ValueError(
                f"{symbol} is not available as a {market_type} market on {exchange_id}"
            )
        rows = exchange.fetch_ohlcv(market["symbol"], timeframe=interval, limit=limit)
    except ccxt.BaseError as error:
        raise RuntimeError(f"{exchange_id} market data request failed") from error
    finally:
        close = getattr(exchange, "close", None)
        if callable(close):
            close()

    if not isinstance(rows, list) or not rows:
        raise RuntimeError("Exchange returned an empty or invalid candle response")
    candles = [
        Candle(int(row[0]), float(row[1]), float(row[2]), float(row[3]), float(row[4]), float(row[5]))
        for row in rows
        if isinstance(row, (list, tuple)) and len(row) >= 6
    ]
    latest_closed_open_time = int(time.time() * 1000) - INTERVAL_MS[interval]
    return [candle for candle in candles if candle.timestamp <= latest_closed_open_time]


def _normalize_symbol(value: str) -> str:
    return "".join(character for character in value.upper() if character.isalnum())
