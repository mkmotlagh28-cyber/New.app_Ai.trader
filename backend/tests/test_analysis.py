import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlparse

from ai_trader.analysis import Candle, analyze, ema, rsi
from ai_trader.markets import fetch_candles


class IndicatorTests(unittest.TestCase):
    def test_ema_requires_enough_values(self):
        with self.assertRaises(ValueError):
            ema([1.0, 2.0], 3)

    def test_rsi_is_one_hundred_for_rising_prices(self):
        self.assertEqual(rsi([float(value) for value in range(16)]), 100.0)

    def test_analysis_returns_signal_team_and_closed_candle_data(self):
        candles = [
            Candle(index, 100 + index, 102 + index, 99 + index, 101 + index, 10)
            for index in range(30)
        ]
        result = analyze(candles, "BTCUSDT", "binance", "15m")
        self.assertEqual(result["side"], "LONG")
        self.assertEqual(result["team"][-1]["agent"], "Team lead")
        self.assertEqual(result["candles"][-1]["close"], 130)

    def test_public_market_data_rejects_unknown_exchange_before_network(self):
        with self.assertRaisesRegex(ValueError, "Unsupported exchange"):
            fetch_candles("unknown", "BTCUSDT", "15m")

    def test_public_market_data_rejects_unsupported_interval(self):
        with self.assertRaisesRegex(ValueError, "Unsupported interval"):
            fetch_candles("binance", "BTCUSDT", "2m")

    @patch("ai_trader.markets.time.time", return_value=1000)
    @patch("ai_trader.markets._get_json")
    def test_only_closed_candles_are_returned(self, get_json, _time):
        get_json.return_value = [
            [800_000, "10", "12", "9", "11", "5"],
            [900_000, "11", "13", "10", "12", "6"],
            [960_000, "12", "14", "11", "13", "7"],
        ]
        candles = fetch_candles("binance", "BTCUSDT", "1m")
        self.assertEqual([candle.timestamp for candle in candles], [800_000, 900_000])

    @patch("ai_trader.markets.time.time", return_value=10_000_000)
    @patch("ai_trader.markets._get_json")
    def test_bybit_hour_interval_uses_minutes_in_exchange_request(self, get_json, _time):
        get_json.return_value = {
            "retCode": 0,
            "result": {"list": [["9000000", "10", "12", "9", "11", "5", "55"]]},
        }
        fetch_candles("bybit", "BTCUSDT", "1h")
        query = parse_qs(urlparse(get_json.call_args.args[0]).query)
        self.assertEqual(query["interval"], ["60"])


if __name__ == "__main__":
    unittest.main()
