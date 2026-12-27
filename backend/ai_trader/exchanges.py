from __future__ import annotations

import ccxt

SUPPORTED_EXCHANGES = {
    "binance": ccxt.binance,
    "toobit": ccxt.toobit,
    "lbank": ccxt.lbank,
}
MARKET_TYPES = {"spot", "swap"}
CONNECTION_MARKET_TYPES = {
    "binance": {"spot", "swap"},
    "toobit": {"spot", "swap"},
    "lbank": {"spot"},
}


def create_exchange(
    exchange_id: str,
    market_type: str,
    api_key: str | None = None,
    secret: str | None = None,
):
    exchange_id = exchange_id.lower()
    if exchange_id not in SUPPORTED_EXCHANGES:
        if exchange_id == "btcc":
            raise ValueError("BTCC is not currently supported by the verified exchange adapter")
        raise ValueError("Unsupported exchange")
    if market_type not in MARKET_TYPES:
        raise ValueError("Market type must be spot or swap")
    if api_key is not None and market_type not in CONNECTION_MARKET_TYPES[exchange_id]:
        raise ValueError(
            f"Read-only balance connections for {exchange_id} support "
            f"{', '.join(sorted(CONNECTION_MARKET_TYPES[exchange_id]))} only"
        )

    exchange = SUPPORTED_EXCHANGES[exchange_id]({
        "enableRateLimit": True,
        "timeout": 10_000,
        "options": {"defaultType": market_type},
    })
    if api_key is not None and secret is not None:
        exchange.apiKey = api_key
        exchange.secret = secret
    return exchange


def check_read_only_credentials(
    exchange_id: str,
    market_type: str,
    api_key: str,
    secret: str,
) -> None:
    import ccxt

    exchange = create_exchange(exchange_id, market_type, api_key, secret)
    try:
        exchange.fetch_balance()
    except ccxt.BaseError as error:
        raise ValueError(
            "Could not verify credentials. Check the exchange, market type, API key, "
            "secret, and read-only account permission."
        ) from error
    finally:
        close = getattr(exchange, "close", None)
        if callable(close):
            exchange.close()

