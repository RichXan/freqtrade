# Freqtrade BTC/ETH Strategy Upgrade Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add an upgraded BTC/ETH Freqtrade futures strategy with trend-strength filters, improved exits, stake-plus-leverage risk targeting, pair-specific profiles, and benchmark comparisons.

**Architecture:** Keep the original strategy unchanged. Add a new strategy class plus small benchmark classes under `work/freqtrade_strategy/user_data/strategies`, then add tests and validation scripts that operate on the existing OKX futures data.

**Tech Stack:** Python, pandas, TA-Lib, Freqtrade strategy API, Dockerized `freqtradeorg/freqtrade:develop`.

---

### Task 1: Tests For Upgraded Strategy Behavior

**Files:**
- Create: `work/freqtrade_strategy/tests/test_enhanced_ema_momentum_strategy.py`
- Modify: none

- [ ] Write tests for ADX/slope/ATR indicator columns, pair-specific profiles, entry filtering, exit filtering, custom stake sizing, leverage clipping, and benchmark strategy importability.
- [ ] Run the tests in the Freqtrade Docker container and verify they fail because the new strategy does not exist.

### Task 2: Implement Upgraded Strategy

**Files:**
- Create: `work/freqtrade_strategy/user_data/strategies/EnhancedEmaMomentumStrategy.py`
- Modify: none

- [ ] Implement indicator calculation: EMA fast/slow, momentum, returns, realized volatility, ADX, ATR, slow EMA slope, rolling breakout bands.
- [ ] Implement pair-specific profiles for BTC/USDT:USDT and ETH/USDT:USDT.
- [ ] Implement entry logic requiring trend, momentum, ADX, slope, ATR breakout, volume, and volatility validity.
- [ ] Implement exit logic using trend quality failure, ATR breakdown, and momentum fade tags.
- [ ] Implement `custom_exit()` for stale losing trades.
- [ ] Implement `leverage()` and `custom_stake_amount()` as separate risk controls.
- [ ] Run the new tests and verify they pass.

### Task 3: Implement Benchmarks

**Files:**
- Create: `work/freqtrade_strategy/user_data/strategies/BenchmarkStrategies.py`
- Modify: `work/freqtrade_strategy/tests/test_enhanced_ema_momentum_strategy.py`

- [ ] Add `HoldTrendBenchmarkStrategy`, `SimpleEmaCrossoverBenchmarkStrategy`, and `PureMomentumBenchmarkStrategy`.
- [ ] Add tests that import these classes and verify basic signal behavior.
- [ ] Run tests and verify they pass.

### Task 4: Validation Tooling

**Files:**
- Create: `work/freqtrade_strategy/tools/walkthrough_enhanced_signals.py`
- Create: `work/freqtrade_strategy/tools/summarize_backtests.py`

- [ ] Add a walkthrough audit that recalculates enhanced entry and exit formulas from OHLCV data and checks mismatches.
- [ ] Add a summarizer that extracts comparable metrics from Freqtrade backtest zip files.
- [ ] Run both tools after backtesting.

### Task 5: Backtests And Reports

**Files:**
- Create: `outputs/freqtrade_strategy_upgrade_report.md`
- Copy/update: WSL `user_data/strategies` files and config as needed.

- [ ] Run Freqtrade `list-strategies`.
- [ ] Run full backtest with baseline, enhanced strategy, and benchmarks.
- [ ] Run three enhanced walk-forward backtests.
- [ ] Run high-fee stress test.
- [ ] Copy user-facing summaries to `outputs`.
- [ ] Deploy strategy files to `/home/xan/freqtrade/user_data/strategies`.
