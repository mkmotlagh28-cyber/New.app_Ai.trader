from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Sequence


@dataclass(frozen=True)
class Candle:
    timestamp: int
    open: float
    high: float
    low: float
    close: float
    volume: float


def ema(values: Sequence[float], period: int) -> float:
    if period < 1 or len(values) < period:
        raise ValueError(f"At least {period} values are required")
    alpha = 2 / (period + 1)
    result = sum(values[:period]) / period
    for value in values[period:]:
        result = value * alpha + result * (1 - alpha)
    return result


def rsi(values: Sequence[float], period: int = 14) -> float:
    if period < 1 or len(values) <= period:
        raise ValueError(f"At least {period + 1} values are required")
    changes = [right - left for left, right in zip(values, values[1:])]
    gains = [max(change, 0) for change in changes[-period:]]
    losses = [max(-change, 0) for change in changes[-period:]]
    average_gain = sum(gains) / period
    average_loss = sum(losses) / period
    if average_loss == 0:
        return 100.0 if average_gain else 50.0
    relative_strength = average_gain / average_loss
    return 100 - 100 / (1 + relative_strength)


def analyze(
    candles: Sequence[Candle],
    symbol: str,
    exchange: str,
    interval: str,
    market_type: str = "spot",
    ai_team: list[dict[str, str]] | None = None,
    ai_manager: dict[str, str] | None = None,
) -> dict:
    if len(candles) < 26:
        raise ValueError("At least 26 closed candles are required for analysis")

    closes = [candle.close for candle in candles]
    ema_9 = ema(closes, 9)
    ema_21 = ema(closes, 21)
    ema_26 = ema(closes, 26)
    ema_12 = ema(closes, 12)
    macd_line = ema_12 - ema_26
    rsi_14 = rsi(closes)

    trend_vote = "LONG" if ema_9 > ema_21 else "SHORT"
    momentum_vote = "LONG" if rsi_14 >= 55 else "SHORT" if rsi_14 <= 45 else "NEUTRAL"
    latest = candles[-1]
    previous_close = candles[-2].close
    true_range = max(
        latest.high - latest.low,
        abs(latest.high - previous_close),
        abs(latest.low - previous_close),
    )
    volatility_pct = (true_range / latest.close) * 100 if latest.close else 0
    risk_vote = "CAUTION" if volatility_pct >= 3 else "OK"

    votes = [vote for vote in (trend_vote, momentum_vote) if vote != "NEUTRAL"]
    side = "NO SIGNAL"
    confidence = 0
    if votes and len(set(votes)) == 1:
        side = votes[0]
        confidence = 75 if len(votes) == 2 else 60
    if risk_vote == "CAUTION":
        confidence = max(0, confidence - 15)
    if confidence < 60:
        side = "NO SIGNAL"

    team = [
        {"agent": "Trend analyst", "vote": trend_vote},
        {"agent": "Momentum analyst", "vote": momentum_vote},
        {"agent": "Risk manager", "vote": risk_vote},
        {
            "agent": "Rule-based team lead",
            "vote": side,
            "reason": "Rule-based indicator consensus; not a prediction or financial advice.",
        },
    ]
    if ai_team is not None and ai_manager is not None:
        team = ai_team + [ai_manager]
        ai_votes = [agent["vote"] for agent in ai_team]
        unanimous = (
            len(ai_votes) == 3
            and all(vote == ai_manager["vote"] for vote in ai_votes)
            and ai_manager["vote"] in {"LONG", "SHORT"}
        )
        if not unanimous or ai_manager["vote"] != side or risk_vote == "CAUTION":
            side = "NO SIGNAL"
            confidence = 0
        else:
            confidence = min(confidence, 75)

    return {
        "symbol": symbol,
        "exchange": exchange,
        "interval": interval,
        "market_type": market_type,
        "mode": "signal",
        "side": side,
        "confidence": confidence,
        "price": latest.close,
        "indicators": {
            "ema_9": ema_9,
            "ema_21": ema_21,
            "rsi_14": rsi_14,
            "macd_line": macd_line,
            "volatility_pct": volatility_pct,
        },
        "team": team,
        "ai_enabled": ai_team is not None,
        "candles": [asdict(candle) for candle in candles[-100:]],
        "warning": "Signals are informational and do not guarantee future results.",
    }
