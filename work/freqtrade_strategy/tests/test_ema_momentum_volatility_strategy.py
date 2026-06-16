import math
import sys
import unittest
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "user_data" / "strategies"))

from EmaMomentumVolatilityStrategy import EmaMomentumVolatilityStrategy


class DummyDataProvider:
    def __init__(self, dataframe):
        self.dataframe = dataframe

    def get_analyzed_dataframe(self, pair, timeframe):
        return self.dataframe, None


class EmaMomentumVolatilityStrategyTest(unittest.TestCase):
    def make_strategy(self):
        return EmaMomentumVolatilityStrategy(config={})

    def test_populate_indicators_calculates_ema_momentum_and_annualized_volatility(self):
        strategy = self.make_strategy()
        dataframe = pd.DataFrame(
            {
                "open": [100 + i * 0.5 for i in range(180)],
                "high": [101 + i * 0.5 for i in range(180)],
                "low": [99 + i * 0.5 for i in range(180)],
                "close": [100 + i * 0.5 for i in range(180)],
                "volume": [10 for _ in range(180)],
            }
        )

        result = strategy.populate_indicators(dataframe.copy(), {})

        self.assertIn("ema_fast", result)
        self.assertIn("ema_slow", result)
        self.assertIn("momentum", result)
        self.assertIn("realized_vol", result)
        self.assertIn("indicators_valid", result)
        self.assertAlmostEqual(
            result["momentum"].iloc[-1],
            dataframe["close"].pct_change(20).iloc[-1],
            places=12,
        )
        expected_vol = dataframe["close"].pct_change().rolling(60).std().iloc[-1] * math.sqrt(1460)
        self.assertAlmostEqual(result["realized_vol"].iloc[-1], expected_vol, places=12)
        self.assertTrue(bool(result["indicators_valid"].iloc[-1]))

    def test_entry_signals_map_trend_and_momentum_to_long_and_short(self):
        strategy = self.make_strategy()
        dataframe = pd.DataFrame(
            {
                "ema_fast": [110.0, 90.0, 105.0],
                "ema_slow": [100.0, 100.0, 100.0],
                "momentum": [0.02, -0.03, -0.01],
                "indicators_valid": [True, True, True],
                "volume": [10.0, 10.0, 10.0],
            }
        )

        result = strategy.populate_entry_trend(dataframe.copy(), {})

        self.assertEqual(result["enter_long"].fillna(0).tolist(), [1, 0, 0])
        self.assertEqual(result["enter_short"].fillna(0).tolist(), [0, 1, 0])
        self.assertEqual(result["enter_tag"].iloc[0], "ema_bullish_momentum_positive")
        self.assertEqual(result["enter_tag"].iloc[1], "ema_bearish_momentum_negative")

    def test_exit_signals_fire_when_direction_conditions_break(self):
        strategy = self.make_strategy()
        dataframe = pd.DataFrame(
            {
                "ema_fast": [90.0, 110.0, 105.0],
                "ema_slow": [100.0, 100.0, 100.0],
                "momentum": [0.02, -0.03, 0.02],
                "indicators_valid": [True, True, True],
                "volume": [10.0, 10.0, 10.0],
            }
        )

        result = strategy.populate_exit_trend(dataframe.copy(), {})

        self.assertEqual(result["exit_long"].fillna(0).tolist(), [1, 1, 0])
        self.assertEqual(result["exit_short"].fillna(0).tolist(), [1, 1, 1])
        self.assertEqual(result["exit_tag"].iloc[0], "signal_reversal")

    def test_leverage_uses_target_volatility_and_clips_to_limits(self):
        strategy = self.make_strategy()
        strategy.dp = DummyDataProvider(
            pd.DataFrame(
                {
                    "realized_vol": [0.20],
                    "indicators_valid": [True],
                }
            )
        )

        leverage = strategy.leverage(
            pair="BTC/USDT:USDT",
            current_time=pd.Timestamp("2026-06-10"),
            current_rate=100.0,
            proposed_leverage=1.0,
            max_leverage=10.0,
            entry_tag=None,
            side="long",
        )
        self.assertAlmostEqual(leverage, 1.75, places=8)

        strategy.dp = DummyDataProvider(pd.DataFrame({"realized_vol": [0.05], "indicators_valid": [True]}))
        self.assertEqual(
            strategy.leverage(
                pair="BTC/USDT:USDT",
                current_time=pd.Timestamp("2026-06-10"),
                current_rate=100.0,
                proposed_leverage=1.0,
                max_leverage=2.5,
                entry_tag=None,
                side="long",
            ),
            2.5,
        )

        strategy.dp = DummyDataProvider(pd.DataFrame({"realized_vol": [0.0], "indicators_valid": [True]}))
        self.assertEqual(
            strategy.leverage(
                pair="BTC/USDT:USDT",
                current_time=pd.Timestamp("2026-06-10"),
                current_rate=100.0,
                proposed_leverage=1.0,
                max_leverage=10.0,
                entry_tag=None,
                side="long",
            ),
            1.0,
        )


if __name__ == "__main__":
    unittest.main()
