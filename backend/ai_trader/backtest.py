from __future__ import annotations

from collections.abc import Sequence

from .analysis import Candle, analyze


def backtest(candles: Sequence[Candle], fee_bps_per_side: float = 5.0) -> dict:
    if not 0 <= fee_bps_per_side <= 100:
        raise ValueError("Fee assumption must be between 0 and 100 basis points per side")
    if len(candles) < 27:
        raise ValueError("At least 27 candles are required for a one-candle backtest")

    returns: list[float] = []
    wins = 0
    evaluated = 0
    round_trip_fee = fee_bps_per_side * 2 / 10_000
    for index in range(25, len(candles) - 1):
        evaluated += 1
        prefix = candles[: index + 1]
        signal = analyze(prefix, "", "", "").get("side")
        if signal not in {"LONG", "SHORT"}:
            continue

        entry = candles[index].close
        exit_price = candles[index + 1].close
        if entry <= 0:
            continue
        direction = 1 if signal == "LONG" else -1
        net_return = direction * (exit_price - entry) / entry - round_trip_fee
        returns.append(net_return)
        if net_return > 0:
            wins += 1

    count = len(returns)
    return {
        "strategy": "Current rule-based signal policy (EMA 9/21 + RSI 14)",
        "holding_period_bars": 1,
        "fee_bps_per_side": fee_bps_per_side,
        "candles_evaluated": evaluated,
        "signals": count,
        "wins": wins,
        "losses": count - wins,
        "win_rate_pct": (wins / count * 100) if count else 0.0,
        "average_net_return_pct": (sum(returns) / count * 100) if count else 0.0,
        "warning": (
            "Historical rule-based simulation only. It excludes spread, slippage, funding, "
            "market impact, portfolio sizing, and execution failures; assumes entry at the "
            "signal candle close and treats overlapping signals independently. It is not predictive."
        ),
    }

