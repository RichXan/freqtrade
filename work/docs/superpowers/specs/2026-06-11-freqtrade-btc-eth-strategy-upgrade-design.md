# Freqtrade BTC/ETH Strategy Upgrade Design

## Goal

Improve the existing BTC/ETH EMA momentum volatility strategy without overwriting the original baseline, then validate it against simple benchmarks and walk-forward periods.

## Scope

Create a new strategy class, benchmark strategies, focused tests, and validation tooling for OKX USDT perpetual futures. Keep the existing `EmaMomentumVolatilityStrategy` unchanged so baseline results remain reproducible.

## Improved Strategy

The upgraded strategy uses the original 6h EMA trend and momentum idea as a base, then adds filters that reject weak trend conditions:

- ADX must exceed a pair-specific threshold.
- Slow EMA slope must exceed a pair-specific absolute threshold in the trade direction.
- Price must confirm a recent ATR breakout in the trade direction.
- Realized volatility must be valid and inside a reasonable tradable range.

BTC and ETH use separate parameter profiles inside the strategy. This keeps the strategy easy to review while avoiding the false assumption that both instruments share the same regime thresholds.

## Exit Logic

The upgraded strategy replaces the original immediate `signal_reversal` exit with more selective exit families:

- trend quality failure: ADX drops or EMA slope direction fails;
- ATR breakdown: price breaks against the active side by an ATR-adjusted threshold;
- momentum fade after profit: profitable trades exit when momentum no longer supports the side;
- stale loser: trades held too long without profit exit through `custom_exit`.

This is intended to reduce churn in sideways markets and make losing exits more explainable.

## Risk Targeting

Risk targeting is split into two callbacks:

- `leverage()` returns a realized-volatility-based leverage between 1x and the pair/exchange cap.
- `custom_stake_amount()` scales the proposed stake using pair-specific risk budgets and realized volatility.

Returning both a scaled stake and a scaled leverage approximates portfolio risk targeting more closely than the baseline, which only adjusted leverage.

## Benchmarks

Add benchmark strategies for the same pairs, timeframe, fee model, and timeranges:

- hold-style trend benchmark;
- simple EMA crossover;
- pure momentum.

These are not meant to be production strategies. They are reference baselines to detect whether the upgraded rule adds real value beyond common simple rules.

## Validation

Validation must include:

- unit tests for indicators, entry filters, exit conditions, stake sizing, leverage sizing, and benchmark strategy loading;
- Freqtrade strategy discovery;
- full OKX futures backtest;
- three walk-forward backtests;
- signal-level walkthrough audit;
- fee/slippage stress test with a higher fee value.

## Success Criteria

Do not optimize for highest in-sample return. Prefer robustness:

- fewer weak-trend entries than the original strategy;
- no broad deterioration in the latest walk-forward segment;
- reduced reliance on the original `signal_reversal` loss pattern;
- survives a higher-fee stress test without implausible fragility;
- shows interpretable differences versus EMA crossover and pure momentum benchmarks.
