import csv
import json
import sys
import zipfile
from pathlib import Path


SUMMARY_FIELDS = [
    "strategy",
    "backtest_start",
    "backtest_end",
    "trades",
    "profit_pct",
    "profit_abs",
    "cagr_pct",
    "sharpe",
    "sortino",
    "profit_factor",
    "max_drawdown_pct",
    "winrate_pct",
    "final_balance",
]


def load_backtest_stats(path: Path) -> dict:
    with zipfile.ZipFile(path) as archive:
        result_names = [
            name
            for name in archive.namelist()
            if name.endswith(".json")
            and not name.endswith(".meta.json")
            and "config" not in name
            and "strategy" not in name
            and "market_change" not in name
        ]
        if not result_names:
            raise ValueError(f"No backtest result json found in {path}")
        return json.loads(archive.read(result_names[0]))


def extract_strategy_summary(stats: dict, strategy_name: str) -> dict:
    strategy = stats["strategy"][strategy_name]
    return {
        "strategy": strategy_name,
        "backtest_start": strategy.get("backtest_start"),
        "backtest_end": strategy.get("backtest_end"),
        "trades": strategy.get("total_trades"),
        "profit_pct": (strategy.get("profit_total") or 0) * 100,
        "profit_abs": strategy.get("profit_total_abs"),
        "cagr_pct": (strategy.get("cagr") or 0) * 100,
        "sharpe": strategy.get("sharpe"),
        "sortino": strategy.get("sortino"),
        "profit_factor": strategy.get("profit_factor"),
        "max_drawdown_pct": (strategy.get("max_drawdown_account") or 0) * 100,
        "winrate_pct": (strategy.get("winrate") or 0) * 100,
        "final_balance": strategy.get("final_balance"),
    }


def summarize_zip(path: Path) -> list[dict]:
    stats = load_backtest_stats(path)
    return [
        extract_strategy_summary(stats, strategy_name)
        for strategy_name in sorted(stats.get("strategy", {}))
    ]


def write_csv(rows: list[dict], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=SUMMARY_FIELDS)
        writer.writeheader()
        writer.writerows(rows)


def main(argv: list[str]) -> None:
    if len(argv) < 3:
        raise SystemExit(
            "Usage: summarize_backtests.py <output.csv> <backtest.zip> [<backtest.zip> ...]"
        )

    output = Path(argv[1])
    rows = []
    for item in argv[2:]:
        path = Path(item)
        for row in summarize_zip(path):
            row = dict(row)
            row["source"] = str(path)
            rows.append(row)

    fields = SUMMARY_FIELDS + ["source"]
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    print(json.dumps(rows, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main(sys.argv)
