import json
import sys
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "user_data" / "strategies"))

from EnhancedEmaMomentumStrategy import EnhancedEmaMomentumStrategy  # noqa: E402


PAIRS = {
    "BTC/USDT:USDT": ROOT
    / "user_data"
    / "data"
    / "okx_validation"
    / "futures"
    / "BTC_USDT_USDT-6h-futures.feather",
    "ETH/USDT:USDT": ROOT
    / "user_data"
    / "data"
    / "okx_validation"
    / "futures"
    / "ETH_USDT_USDT-6h-futures.feather",
}

REQUIRED_ANALYZED_COLUMNS = {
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
}


def normalize_columns(dataframe: pd.DataFrame) -> pd.DataFrame:
    dataframe = dataframe.copy()
    if "date" not in dataframe.columns:
        first_col = dataframe.columns[0]
        if first_col not in {"open", "high", "low", "close", "volume"}:
            dataframe = dataframe.rename(columns={first_col: "date"})
    return dataframe


def bool_series(dataframe: pd.DataFrame, column: str) -> pd.Series:
    if column not in dataframe:
        return pd.Series(False, index=dataframe.index)
    return dataframe[column].fillna(0).astype(bool)


def audit_pair_dataframe(pair: str, dataframe: pd.DataFrame) -> tuple[dict, pd.DataFrame]:
    strategy = EnhancedEmaMomentumStrategy(config={})
    profile = strategy.profile_for_pair(pair)

    analyzed = normalize_columns(dataframe)
    if not REQUIRED_ANALYZED_COLUMNS.issubset(analyzed.columns):
        analyzed = strategy.populate_indicators(analyzed.copy(), {"pair": pair})

    analyzed = strategy.populate_entry_trend(analyzed.copy(), {"pair": pair})
    analyzed = strategy.populate_exit_trend(analyzed, {"pair": pair})

    expected_long = (
        (analyzed["ema_fast"] > analyzed["ema_slow"])
        & (analyzed["momentum"] >= profile["momentum_entry"])
        & (analyzed["adx"] >= profile["adx_min"])
        & (analyzed["ema_slow_slope"] >= profile["ema_slope_min"])
        & (analyzed["close"] >= analyzed["long_breakout_level"])
        & analyzed["indicators_valid"]
        & (analyzed["volume"] > 0)
    )
    expected_short = (
        (analyzed["ema_fast"] < analyzed["ema_slow"])
        & (analyzed["momentum"] <= -profile["momentum_entry"])
        & (analyzed["adx"] >= profile["adx_min"])
        & (analyzed["ema_slow_slope"] <= -profile["ema_slope_min"])
        & (analyzed["close"] <= analyzed["short_breakout_level"])
        & analyzed["indicators_valid"]
        & (analyzed["volume"] > 0)
    )
    expected_exit_long = (
        (
            analyzed["close"]
            < (analyzed["ema_slow"] - analyzed["atr"] * profile["atr_exit_mult"])
        )
        | (
            (analyzed["adx"] < profile["adx_exit"])
            & (analyzed["ema_slow_slope"] < profile["ema_slope_min"] * 0.5)
            & (analyzed["momentum"] < 0)
        )
    ) & analyzed["indicators_valid"]
    expected_exit_short = (
        (
            analyzed["close"]
            > (analyzed["ema_slow"] + analyzed["atr"] * profile["atr_exit_mult"])
        )
        | (
            (analyzed["adx"] < profile["adx_exit"])
            & (analyzed["ema_slow_slope"] > -profile["ema_slope_min"] * 0.5)
            & (analyzed["momentum"] > 0)
        )
    ) & analyzed["indicators_valid"]

    actual_long = bool_series(analyzed, "enter_long")
    actual_short = bool_series(analyzed, "enter_short")
    actual_exit_long = bool_series(analyzed, "exit_long")
    actual_exit_short = bool_series(analyzed, "exit_short")

    mismatches = {
        "enter_long": int((actual_long != expected_long).sum()),
        "enter_short": int((actual_short != expected_short).sum()),
        "exit_long": int((actual_exit_long != expected_exit_long).sum()),
        "exit_short": int((actual_exit_short != expected_exit_short).sum()),
    }

    valid_rows = analyzed.loc[analyzed["indicators_valid"]]
    summary = {
        "pair": pair,
        "rows": int(len(analyzed)),
        "valid_indicator_rows": int(analyzed["indicators_valid"].sum()),
        "enter_long": int(actual_long.sum()),
        "enter_short": int(actual_short.sum()),
        "exit_long": int(actual_exit_long.sum()),
        "exit_short": int(actual_exit_short.sum()),
        "mismatches": mismatches,
        "first_valid_date": str(valid_rows["date"].iloc[0]) if not valid_rows.empty and "date" in valid_rows else None,
        "last_date": str(analyzed["date"].iloc[-1]) if "date" in analyzed else None,
        "last_realized_vol": float(analyzed["realized_vol"].iloc[-1]),
    }

    signal_rows = analyzed[actual_long | actual_short | actual_exit_long | actual_exit_short].copy()
    sample_columns = [
        "date",
        "close",
        "ema_fast",
        "ema_slow",
        "momentum",
        "adx",
        "atr",
        "ema_slow_slope",
        "realized_vol",
        "enter_long",
        "enter_short",
        "exit_long",
        "exit_short",
        "enter_tag",
        "exit_tag",
    ]
    sample = signal_rows[[col for col in sample_columns if col in signal_rows.columns]].tail(20)
    sample.insert(0, "pair", pair)
    return summary, sample


def main() -> None:
    summaries = []
    samples = []
    for pair, path in PAIRS.items():
        summary, sample = audit_pair_dataframe(pair, pd.read_feather(path))
        summaries.append(summary)
        samples.append(sample)

    out_dir = ROOT / "user_data" / "backtest_results" / "walkthrough_enhanced"
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "walkthrough_enhanced_summary.json").write_text(
        json.dumps(summaries, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    pd.concat(samples, ignore_index=True).to_csv(
        out_dir / "walkthrough_enhanced_signal_samples.csv",
        index=False,
    )
    print(json.dumps(summaries, indent=2, ensure_ascii=False))

    total_mismatches = sum(sum(item["mismatches"].values()) for item in summaries)
    if total_mismatches:
        raise SystemExit(f"Enhanced walkthrough found {total_mismatches} mismatches")


if __name__ == "__main__":
    main()
