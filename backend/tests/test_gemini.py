import unittest
from unittest.mock import patch

from ai_trader.gemini import GeminiUnavailable, analyze_team, chat_reply, manage_consensus


class GeminiTests(unittest.TestCase):
    @patch.dict("os.environ", {}, clear=True)
    def test_chat_requires_server_side_configuration(self):
        with self.assertRaisesRegex(GeminiUnavailable, "GEMINI_API_KEY"):
            chat_reply("Hello")

    @patch("ai_trader.gemini._generate")
    def test_team_rejects_malformed_or_unsafe_ai_votes(self, generate):
        generate.side_effect = [
            '{"stance":"BUY","reason":"go"}',
            '{"stance":"SHORT","reason":"down"}',
            '{"stance":"LONG","reason":"up"}',
        ]
        result = analyze_team({"symbol": "BTCUSDT", "price": 100})
        self.assertEqual([item["vote"] for item in result], ["NO TRADE", "SHORT", "LONG"])
        self.assertEqual(manage_consensus(result)["vote"], "NO TRADE")

    @patch("ai_trader.gemini._generate", return_value="Short-term trend is down.")
    def test_manager_requires_unanimous_agreement(self, _generate):
        analysts = [
            {"agent": "Trend analyst", "vote": "SHORT", "reason": "trend"},
            {"agent": "Momentum analyst", "vote": "SHORT", "reason": "momentum"},
            {"agent": "Risk manager", "vote": "SHORT", "reason": "risk"},
        ]
        result = manage_consensus(analysts)
        self.assertEqual(result["vote"], "SHORT")
        self.assertEqual(result["reason"], "Short-term trend is down.")

    def test_manager_blocks_conflicting_votes(self):
        analysts = [
            {"agent": "Trend analyst", "vote": "LONG", "reason": "trend"},
            {"agent": "Momentum analyst", "vote": "SHORT", "reason": "momentum"},
            {"agent": "Risk manager", "vote": "LONG", "reason": "risk"},
        ]
        self.assertEqual(manage_consensus(analysts)["vote"], "NO TRADE")


if __name__ == "__main__":
    unittest.main()
