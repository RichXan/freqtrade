import json
import sys
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "user_data" / "strategies"))

from EmaMomentumVolatilityStrategy import EmaMomentumVolatilityStrategy


PAIRS = {
    "BTC/USDT:USDT": ROOT / "user_data" / "data" / "okx_validation" / "futures" / "BTC_USDT_USDT-6h-futures.feather",
    "ETH/USDT:USDT": ROOT / "user_data" / "data" / "okx_validation" / "futures" / "ETH_USDT_USDT-6h-futures.feather",
}


def normalize_columns(dataframe: pd.DataFrame) -> pd.DataFrame:
    dataframe = dataframe.copy()
    if "date" not in dataframe.columns:
        first_col = dataframe.columns[0]
        if first_col not in {"open", "high", "low", "close", "volume"}:
            dataframe = dataframe.rename(columns={first_col: "date"})
    return dataframe


def audit_pair(pair: str, path: Path) -> tuple[dict, pd.DataFrame]:
    strategy = EmaMomentumVolatilityStrategy(config={})
    raw = normalize_columns(pd.read_feather(path))
    analyzed = strategy.populate_indicators(raw.copy(), {"pair": pair})
    analyzed = strategy.populate_entry_trend(analyzed, {"pair": pair})
    analyzed = strategy.populate_exit_trend(analyzed, {"pair": pair})

    expected_long = (
        (analyzed["ema_fast"] > analyzed["ema_slow"])
        & (analyzed["momentum"] > 0)
        & analyzed["indicators_valid"]
        & (analyzed["volume"] > 0)
    )
    expected_short = (
        (analyzed["ema_fast"] < analyzed["ema_slow"])
        & (analyzed["momentum"] < 0)
        & analyzed["indicators_valid"]
        & (analyzed["volume"] > 0)
    )
    expected_exit_long = (
        ((analyzed["ema_fast"] < analyzed["ema_slow"]) | (analyzed["momentum"] < 0))
        & analyzed["indicators_valid"]
    )
    expected_exit_short = (
        ((analyzed["ema_fast"] > analyzed["ema_slow"]) | (analyzed["momentum"] > 0))
        & analyzed["indicators_valid"]
    )

    actual_long = analyzed.get("enter_long", 0).fillna(0).astype(bool)
    actual_short = analyzed.get("enter_short", 0).fillna(0).astype(bool)
    actual_exit_long = analyzed.get("exit_long", 0).fillna(0).astype(bool)
    actual_exit_short = analyzed.get("exit_short", 0).fillna(0).astype(bool)

    mismatches = {
        "enter_long": int((actual_long != expected_long).sum()),
        "enter_short": int((actual_short != expected_short).sum()),
        "exit_long": int((actual_exit_long != expected_exit_long).sum()),
        "exit_short": int((actual_exit_short != expected_exit_short).sum()),
    }

    summary = {
        "pair": pair,
        "rows": int(len(analyzed)),
        "valid_indicator_rows": int(analyzed["indicators_valid"].sum()),
        "enter_long": int(actual_long.sum()),
        "enter_short": int(actual_short.sum()),
        "exit_long": int(actual_exit_long.sum()),
        "exit_short": int(actual_exit_short.sum()),
        "mismatches": mismatches,
        "first_valid_date": str(analyzed.loc[analyzed["indicators_valid"], "date"].iloc[0]),
        "last_date": str(analyzed["date"].iloc[-1]),
        "last_realized_vol": float(analyzed["realized_vol"].iloc[-1]),
    }

    signal_rows = analyzed[
        actual_long | actual_short | actual_exit_long | actual_exit_short
    ].copy()
    sample_columns = [
        "date",
        "close",
        "ema_fast",
        "ema_slow",
        "momentum",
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
        summary, sample = audit_pair(pair, path)
        summaries.append(summary)
        samples.append(sample)

    out_dir = ROOT / "user_data" / "backtest_results" / "walkthrough"
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "walkthrough_summary.json").write_text(
        json.dumps(summaries, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    pd.concat(samples, ignore_index=True).to_csv(out_dir / "walkthrough_signal_samples.csv", index=False)
    print(json.dumps(summaries, indent=2, ensure_ascii=False))

    total_mismatches = sum(sum(item["mismatches"].values()) for item in summaries)
    if total_mismatches:
        raise SystemExit(f"Signal walkthrough found {total_mismatches} mismatches")


if __name__ == "__main__":
    main()
