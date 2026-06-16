import math
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "user_data" / "strategies"))

from BenchmarkStrategies import (  # noqa: E402
    HoldTrendBenchmarkStrategy,
    PureMomentumBenchmarkStrategy,
    SimpleEmaCrossoverBenchmarkStrategy,
)
from EnhancedEmaMomentumStrategy import EnhancedEmaMomentumStrategy  # noqa: E402


class DummyDataProvider:
    def __init__(self, dataframe):
        self.dataframe = dataframe

    def get_analyzed_dataframe(self, pair, timeframe):
        return self.dataframe, None


class DummyTrade:
    def __init__(self, is_short=False, open_date_utc=None):
        self.is_short = is_short
        self.open_date_utc = open_date_utc or datetime(2026, 1, 1, tzinfo=timezone.utc)


class EnhancedEmaMomentumStrategyTest(unittest.TestCase):
    def make_strategy(self):
        return EnhancedEmaMomentumStrategy(config={})

    def make_ohlcv(self, rows=220):
        closes = [100 + i * 0.4 + 5 * math.sin(i / 3) for i in range(rows)]
        return pd.DataFrame(
            {
                "open": [value - 0.2 for value in closes],
                "high": [value + 1.0 for value in closes],
                "low": [value - 1.0 for value in closes],
                "close": closes,
                "volume": [100.0 for _ in closes],
            }
        )

    def test_populate_indicators_adds_trend_strength_and_breakout_columns(self):
        strategy = self.make_strategy()

        result = strategy.populate_indicators(
            self.make_ohlcv(),
            {"pair": "BTC/USDT:USDT"},
        )

        for column in [
            "ema_fast",
            "ema_slow",
            "momentum",
            "realized_vol",
            "adx",
            "atr",
            "ema_slow_slope",
            "long_breakout_level",
            "short_breakout_level",
            "tradable_volatility",
            "indicators_valid",
        ]:
            self.assertIn(column, result)

        self.assertTrue(bool(result["indicators_valid"].iloc[-1]))
        self.assertGreater(result["adx"].iloc[-1], 0)
        self.assertGreater(result["atr"].iloc[-1], 0)

    def test_entry_signals_require_trend_strength_filters(self):
        strategy = self.make_strategy()
        dataframe = pd.DataFrame(
            {
                "close": [112.0, 112.0, 88.0, 112.0],
                "ema_fast": [105.0, 105.0, 95.0, 105.0],
                "ema_slow": [100.0, 100.0, 100.0, 100.0],
                "momentum": [0.03, 0.03, -0.03, 0.03],
                "realized_vol": [0.35, 0.35, 0.35, 0.35],
                "adx": [30.0, 10.0, 32.0, 30.0],
                "atr": [4.0, 4.0, 4.0, 4.0],
                "ema_slow_slope": [0.008, 0.008, -0.008, 0.0001],
                "long_breakout_level": [110.0, 110.0, 110.0, 110.0],
                "short_breakout_level": [90.0, 90.0, 90.0, 90.0],
                "tradable_volatility": [True, True, True, True],
                "indicators_valid": [True, True, True, True],
                "volume": [10.0, 10.0, 10.0, 10.0],
            }
        )

        result = strategy.populate_entry_trend(dataframe.copy(), {"pair": "BTC/USDT:USDT"})

        self.assertEqual(result["enter_long"].fillna(0).tolist(), [1, 0, 0, 0])
        self.assertEqual(result["enter_short"].fillna(0).tolist(), [0, 0, 1, 0])
        self.assertEqual(result["enter_tag"].iloc[0], "enhanced_trend_long")
        self.assertEqual(result["enter_tag"].iloc[2], "enhanced_trend_short")

    def test_exit_signals_use_quality_failure_and_atr_breakdown(self):
        strategy = self.make_strategy()
        dataframe = pd.DataFrame(
            {
                "close": [94.0, 101.0, 106.0, 99.0],
                "ema_fast": [101.0, 101.0, 99.0, 99.0],
                "ema_slow": [100.0, 100.0, 100.0, 100.0],
                "momentum": [0.01, -0.02, -0.01, 0.02],
                "adx": [30.0, 12.0, 30.0, 12.0],
                "atr": [4.0, 4.0, 4.0, 4.0],
                "ema_slow_slope": [0.006, 0.0001, -0.006, -0.0001],
                "realized_vol": [0.35, 0.35, 0.35, 0.35],
                "tradable_volatility": [True, True, True, True],
                "indicators_valid": [True, True, True, True],
                "volume": [10.0, 10.0, 10.0, 10.0],
            }
        )

        result = strategy.populate_exit_trend(dataframe.copy(), {"pair": "BTC/USDT:USDT"})

        self.assertEqual(result["exit_long"].fillna(0).tolist(), [1, 1, 0, 0])
        self.assertEqual(result["exit_short"].fillna(0).tolist(), [0, 0, 1, 1])
        self.assertIn(result["exit_tag"].iloc[0], {"atr_breakdown_long", "trend_quality_failure_long"})

    def test_custom_exit_handles_profit_momentum_fade_and_stale_losers(self):
        strategy = self.make_strategy()
        strategy.dp = DummyDataProvider(
            pd.DataFrame(
                {
                    "momentum": [-0.01],
                    "indicators_valid": [True],
                }
            )
        )

        fade = strategy.custom_exit(
            pair="BTC/USDT:USDT",
            trade=DummyTrade(is_short=False),
            current_time=datetime(2026, 1, 2, tzinfo=timezone.utc),
            current_rate=100.0,
            current_profit=0.03,
        )
        self.assertEqual(fade, "momentum_fade_profit_long")

        stale = strategy.custom_exit(
            pair="BTC/USDT:USDT",
            trade=DummyTrade(
                is_short=False,
                open_date_utc=datetime(2026, 1, 1, tzinfo=timezone.utc),
            ),
            current_time=datetime(2026, 1, 6, tzinfo=timezone.utc),
            current_rate=100.0,
            current_profit=-0.02,
        )
        self.assertEqual(stale, "stale_loser")

    def test_risk_targeting_splits_stake_and_leverage(self):
        strategy = self.make_strategy()
        strategy.dp = DummyDataProvider(
            pd.DataFrame(
                {
                    "realized_vol": [0.70],
                    "indicators_valid": [True],
                }
            )
        )

        stake = strategy.custom_stake_amount(
            pair="BTC/USDT:USDT",
            current_time=pd.Timestamp("2026-06-10"),
            current_rate=100.0,
            proposed_stake=100.0,
            min_stake=10.0,
            max_stake=500.0,
            leverage=1.0,
            entry_tag=None,
            side="long",
        )
        self.assertAlmostEqual(stake, 50.0, places=8)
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

        strategy.dp = DummyDataProvider(pd.DataFrame({"realized_vol": [0.0875], "indicators_valid": [True]}))
        self.assertAlmostEqual(
            strategy.leverage(
                pair="BTC/USDT:USDT",
                current_time=pd.Timestamp("2026-06-10"),
                current_rate=100.0,
                proposed_leverage=1.0,
                max_leverage=10.0,
                entry_tag=None,
                side="long",
            ),
            2.0,
            places=8,
        )
        self.assertAlmostEqual(
            strategy.custom_stake_amount(
                pair="BTC/USDT:USDT",
                current_time=pd.Timestamp("2026-06-10"),
                current_rate=100.0,
                proposed_stake=100.0,
                min_stake=10.0,
                max_stake=500.0,
                leverage=2.0,
                entry_tag=None,
                side="long",
            ),
            160.0,
            places=8,
        )

    def test_benchmark_strategies_are_importable_and_emit_basic_signals(self):
        dataframe = pd.DataFrame(
            {
                "open": [100.0, 101.0, 102.0, 103.0],
                "high": [101.0, 102.0, 103.0, 104.0],
                "low": [99.0, 100.0, 101.0, 102.0],
                "close": [100.0, 102.0, 104.0, 106.0],
                "ema_fast": [101.0, 102.0, 103.0, 104.0],
                "ema_slow": [100.0, 101.0, 102.0, 103.0],
                "momentum": [0.0, 0.01, 0.02, 0.03],
                "volume": [10.0, 10.0, 10.0, 10.0],
            }
        )

        for strategy_class in [
            HoldTrendBenchmarkStrategy,
            SimpleEmaCrossoverBenchmarkStrategy,
            PureMomentumBenchmarkStrategy,
        ]:
            strategy = strategy_class(config={})
            result = strategy.populate_entry_trend(dataframe.copy(), {"pair": "BTC/USDT:USDT"})
            self.assertIn("enter_long", result)
            self.assertGreaterEqual(result["enter_long"].fillna(0).sum(), 1)


if __name__ == "__main__":
    unittest.main()
