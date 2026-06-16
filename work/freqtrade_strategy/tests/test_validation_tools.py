import sys
import unittest
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "user_data" / "strategies"))

from summarize_backtests import extract_strategy_summary  # noqa: E402
from walkthrough_enhanced_signals import audit_pair_dataframe  # noqa: E402


class ValidationToolsTest(unittest.TestCase):
    def test_extract_strategy_summary_returns_comparable_metrics(self):
        stats = {
            "strategy": {
                "EnhancedEmaMomentumStrategy": {
                    "backtest_start": "2023-01-01 00:00:00",
                    "backtest_end": "2024-01-01 00:00:00",
                    "total_trades": 12,
                    "profit_total": 0.1234,
                    "profit_total_abs": 123.4,
                    "cagr": 0.12,
                    "sharpe": 1.2,
                    "sortino": 1.5,
                    "profit_factor": 1.4,
                    "max_drawdown_account": 0.05,
                    "winrate": 0.42,
                    "final_balance": 10123.4,
                }
            }
        }

        summary = extract_strategy_summary(stats, "EnhancedEmaMomentumStrategy")

        self.assertEqual(summary["strategy"], "EnhancedEmaMomentumStrategy")
        self.assertEqual(summary["trades"], 12)
        self.assertAlmostEqual(summary["profit_pct"], 12.34)
        self.assertAlmostEqual(summary["max_drawdown_pct"], 5.0)

    def test_audit_pair_dataframe_reports_zero_mismatches_for_generated_signals(self):
        dataframe = pd.DataFrame(
            {
                "date": pd.date_range("2026-01-01", periods=4, freq="6h", tz="UTC"),
                "close": [112.0, 112.0, 88.0, 100.0],
                "ema_fast": [105.0, 105.0, 95.0, 100.0],
                "ema_slow": [100.0, 100.0, 100.0, 100.0],
                "momentum": [0.03, 0.03, -0.03, 0.00],
                "realized_vol": [0.35, 0.35, 0.35, 0.35],
                "adx": [30.0, 10.0, 32.0, 30.0],
                "atr": [4.0, 4.0, 4.0, 4.0],
                "ema_slow_slope": [0.008, 0.008, -0.008, 0.0],
                "long_breakout_level": [110.0, 110.0, 110.0, 110.0],
                "short_breakout_level": [90.0, 90.0, 90.0, 90.0],
                "tradable_volatility": [True, True, True, True],
                "indicators_valid": [True, True, True, True],
                "volume": [10.0, 10.0, 10.0, 10.0],
            }
        )

        summary, sample = audit_pair_dataframe("BTC/USDT:USDT", dataframe)

        self.assertEqual(sum(summary["mismatches"].values()), 0)
        self.assertEqual(summary["enter_long"], 1)
        self.assertEqual(summary["enter_short"], 1)
        self.assertFalse(sample.empty)


if __name__ == "__main__":
    unittest.main()
