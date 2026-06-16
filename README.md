# Freqtrade BTC/ETH Strategy Research

This repository contains a Freqtrade research project for BTC/ETH USDT perpetual futures.

## Contents

- `work/freqtrade_strategy/user_data/strategies/EmaMomentumVolatilityStrategy.py`
  - Original EMA trend + momentum + volatility leverage strategy.
- `work/freqtrade_strategy/user_data/strategies/EnhancedEmaMomentumStrategy.py`
  - Upgraded strategy with ADX, EMA slope, ATR breakout filters, pair-specific profiles, custom stake sizing, and volatility-based leverage.
- `work/freqtrade_strategy/user_data/strategies/BenchmarkStrategies.py`
  - Hold-style, EMA crossover, and pure momentum benchmark strategies.
- `work/freqtrade_strategy/user_data/config_okx_futures_backtest.json`
  - OKX futures backtest configuration with the OKX `fetchMarkets: ["swap"]` workaround.
- `work/freqtrade_strategy/tests/`
  - Unit tests for strategy behavior and validation tools.
- `work/freqtrade_strategy/tools/`
  - Walk-through audit and backtest summary scripts.
- `outputs/`
  - Human-readable validation reports and summary CSV/JSON files.

## What Is Not Committed

The repository intentionally excludes generated or local-only artifacts:

- downloaded OHLCV/funding/mark-price data;
- Freqtrade backtest result zip files;
- logs;
- Python caches;
- temporary exchange experiment configs;
- production-like local configs that may contain credentials.

## Main Report

Open the HTML report locally:

```text
outputs/freqtrade_strategy_upgrade_report.html
```

## Validation Summary

Latest validation performed in Docker with `freqtradeorg/freqtrade:develop`:

- 12 unit tests passed.
- Freqtrade strategy discovery passed.
- Enhanced strategy walk-through mismatch count was 0 for BTC and ETH.
- Full comparison and walk-forward summaries are available in `outputs/`.
