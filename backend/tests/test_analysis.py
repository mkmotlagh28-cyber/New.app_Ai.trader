import unittest
from unittest.mock import patch

from ai_trader.analysis import Candle, analyze, ema, rsi
from ai_trader.markets import fetch_candles


class FakeExchange:
    def __init__(self, rows):
        self.markets = {
            "BTC/USDT": {
                "id": "BTCUSDT",
                "symbol": "BTC/USDT",
                "spot": True,
                "swap": False,
            },
            "BTC/USDT:USDT": {
                "id": "BTCUSDT",
                "symbol": "BTC/USDT:USDT",
                "spot": False,
                "swap": True,
            },
        }
        self.rows = rows
        self.closed = False

    def load_markets(self):
        return self.markets

    def fetch_ohlcv(self, symbol, timeframe, limit):
        self.last_request = (symbol, timeframe, limit)
        return self.rows

    def close(self):
        self.closed = True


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
        self.assertEqual(result["team"][-1]["agent"], "Rule-based team lead")
        self.assertEqual(result["candles"][-1]["close"], 130)

    def test_public_market_data_rejects_unknown_exchange_before_network(self):
        with self.assertRaisesRegex(ValueError, "Unsupported exchange"):
            fetch_candles("unknown", "BTCUSDT", "15m")

    def test_public_market_data_rejects_unsupported_interval(self):
        with self.assertRaisesRegex(ValueError, "Unsupported interval"):
            fetch_candles("binance", "BTCUSDT", "2m")

    @patch("ai_trader.markets.time.time", return_value=1000)
    @patch("ai_trader.markets.create_exchange")
    def test_only_closed_candles_are_returned(self, create_exchange, _time):
        exchange = FakeExchange([
            [800_000, 10, 12, 9, 11, 5],
            [900_000, 11, 13, 10, 12, 6],
            [960_000, 12, 14, 11, 13, 7],
        ])
        create_exchange.return_value = exchange
        candles = fetch_candles("binance", "BTCUSDT", "1m")
        self.assertEqual([candle.timestamp for candle in candles], [800_000, 900_000])
        self.assertTrue(exchange.closed)

    @patch("ai_trader.markets.create_exchange")
    def test_swap_uses_contract_symbol_and_market_type(self, create_exchange):
        exchange = FakeExchange([[900_000, 10, 12, 9, 11, 5]])
        create_exchange.return_value = exchange
        fetch_candles("lbank", "BTCUSDT", "15m", market_type="swap")
        create_exchange.assert_called_once_with("lbank", "swap")
        self.assertEqual(exchange.last_request, ("BTC/USDT:USDT", "15m", 100))

    def test_btcc_is_rejected_without_guessed_api(self):
        with self.assertRaisesRegex(ValueError, "BTCC is not currently supported"):
            fetch_candles("btcc", "BTCUSDT", "15m")

    @patch("ai_trader.markets.create_exchange")
    def test_market_type_must_be_supported(self, create_exchange):
        with self.assertRaisesRegex(ValueError, "Market type must be spot or swap"):
            fetch_candles("binance", "BTCUSDT", "15m", market_type="future")
        create_exchange.assert_not_called()


if __name__ == "__main__":
    unittest.main()
