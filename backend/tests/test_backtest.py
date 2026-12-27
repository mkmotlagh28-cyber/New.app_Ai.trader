import unittest

from ai_trader.analysis import Candle
from ai_trader.backtest import backtest


class BacktestTests(unittest.TestCase):
    def test_rising_market_generates_long_signals_and_positive_net_returns(self):
        candles = [
            Candle(index, 100 + index, 102 + index, 99 + index, 101 + index, 10)
            for index in range(40)
        ]

        result = backtest(candles)

        self.assertEqual(
            result["strategy"],
            "Current rule-based signal policy (EMA 9/21 + RSI 14)",
        )
        self.assertGreater(result["signals"], 0)
        self.assertEqual(result["wins"], result["signals"])
        self.assertGreater(result["average_net_return_pct"], 0)
        self.assertEqual(result["holding_period_bars"], 1)

    def test_rejects_insufficient_candles_and_invalid_fee_assumptions(self):
        candles = [
            Candle(index, 100, 102, 99, 101, 10)
            for index in range(26)
        ]
        with self.assertRaisesRegex(ValueError, "At least 27"):
            backtest(candles)

        candles.append(Candle(26, 126, 128, 125, 127, 10))
        with self.assertRaisesRegex(ValueError, "Fee assumption"):
            backtest(candles, 100.1)


if __name__ == "__main__":
    unittest.main()
