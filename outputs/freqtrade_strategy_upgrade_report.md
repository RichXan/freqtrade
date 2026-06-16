# Freqtrade BTC/ETH 策略升级验证报告

生成时间：2026-06-11  
交易所数据：OKX USDT 永续合约  
镜像：freqtradeorg/freqtrade:develop  
增强策略：`EnhancedEmaMomentumStrategy`

## 1. 已完成的改造

保留原策略 `EmaMomentumVolatilityStrategy` 不动，新增增强版策略与三个 benchmark。

新增文件：

- `/home/xan/freqtrade/user_data/strategies/EnhancedEmaMomentumStrategy.py`
- `/home/xan/freqtrade/user_data/strategies/BenchmarkStrategies.py`

增强版策略解决点：

- 增加 ADX 趋势强度过滤。
- 增加慢 EMA slope 方向过滤。
- 增加 ATR breakout 确认，减少均线缠绕区交易。
- 重做退出逻辑，不再使用原始 `signal_reversal`。
- 使用 `custom_stake_amount()` 调整仓位，使用 `leverage()` 调整杠杆。
- BTC 与 ETH 使用不同参数 profile。
- 增加 hold-style、EMA crossover、pure momentum 三个基准策略。

## 2. 单元与策略加载验证

- 单元测试：12 个测试全部通过。
- Freqtrade `list-strategies`：原策略、增强策略、三个 benchmark 全部状态 OK。
- Walk-through 信号审计：BTC/ETH 入场与退出 mismatch 全部为 0。

## 3. 完整回测对比

时间范围：2023-06-20 12:00:00 至 2026-06-10 00:00:00  
初始资金：10000 USDT  
默认手续费：OKX 回测默认 0.05%/side

| 策略 | 交易数 | 收益率 | Sharpe | Sortino | Profit factor | 最大回撤 | 胜率 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 原策略 | 729 | 1.07% | 0.43 | 0.76 | 1.10 | 1.09% | 38.00% |
| 增强策略 | 204 | 1.12% | 0.48 | 1.02 | 1.37 | 0.31% | 47.06% |
| Hold-style benchmark | 2 | 1.08% | 0.03 | -100.00 | 12.69 | 0.09% | 50.00% |
| Simple EMA crossover benchmark | 151 | 3.26% | 0.46 | 2.87 | 1.97 | 0.62% | 26.49% |
| Pure momentum benchmark | 952 | 0.03% | 0.01 | 0.03 | 1.00 | 2.10% | 30.88% |

结论：

- 增强策略相对原策略：交易数减少约 72%，最大回撤从 1.09% 降到 0.31%，胜率从 38.00% 升至 47.06%，Profit factor 从 1.10 升至 1.37。
- 增强策略优于 pure momentum，略优于 hold-style proxy。
- 但 simple EMA crossover benchmark 总收益更高，说明增强策略不是最终最优版本，还需要继续研究为什么简单趋势持有更有效。

## 4. Signal Reversal 问题

原策略退出贡献：

| Exit reason | 交易数 | 收益贡献 |
|---|---:|---:|
| `signal_reversal` | 544 | -9.19% |
| `roi` | 131 | +8.98% |
| `trailing_stop_loss` | 46 | +2.20% |
| `stop_loss` | 6 | -0.88% |

增强策略退出贡献：

| Exit reason | 交易数 | 收益贡献 |
|---|---:|---:|
| `roi` | 75 | +3.50% |
| `trailing_stop_loss` | 18 | +0.61% |
| `momentum_fade_profit_long` | 2 | +0.04% |
| `momentum_fade_profit_short` | 1 | +0.02% |
| `atr_breakdown_long` | 3 | -0.19% |
| `atr_breakdown_short` | 3 | -0.21% |
| `stop_loss` | 7 | -0.46% |
| `stale_loser` | 95 | -2.19% |

结论：旧的 `signal_reversal` 大额亏损已被移除。新的主要亏损来源是 `stale_loser`，说明下一轮应重点优化“趋势未延续但也未触发止盈”的持仓处理。

## 5. Walk-forward 验证

| 区间 | 实际回测起止 | 交易数 | 收益率 | Sharpe | Profit factor | 最大回撤 | 胜率 |
|---|---|---:|---:|---:|---:|---:|---:|
| 20230514-20240514 | 2023-06-20 12:00 -> 2024-05-14 00:00 | 51 | +0.39% | 0.56 | 1.55 | 0.17% | 45.10% |
| 20240514-20250514 | 2024-05-14 00:00 -> 2025-05-14 00:00 | 76 | +0.28% | 0.34 | 1.22 | 0.28% | 50.00% |
| 20250514-20260610 | 2025-05-14 00:00 -> 2026-06-10 00:00 | 77 | +0.47% | 0.60 | 1.45 | 0.31% | 45.45% |

结论：原策略最近一段为 -0.58%，增强策略最近一段为 +0.47%，最近区间退化问题有改善。

## 6. 高费率/滑点压力测试

使用 `--fee 0.001`，相当于开仓和平仓各按 0.10% 计费，用于粗略覆盖更高手续费和滑点压力。

| 策略 | 交易数 | 收益率 | Sharpe | Profit factor | 最大回撤 | 胜率 |
|---|---:|---:|---:|---:|---:|---:|
| 增强策略 fee=0.001 | 202 | +0.92% | 0.39 | 1.29 | 0.32% | 46.53% |

结论：增强策略在高费率压力下仍为正，但收益边际仍然偏薄。

## 7. Walk-through 信号审计

| Pair | K 线数 | 有效指标行 | 多头入场 | 空头入场 | 多头退出 | 空头退出 | mismatch |
|---|---:|---:|---:|---:|---:|---:|---:|
| BTC/USDT:USDT | 4497 | 4368 | 158 | 92 | 1408 | 1965 | 0 |
| ETH/USDT:USDT | 4497 | 4368 | 151 | 90 | 1748 | 1576 | 0 |

## 8. 产物

- `outputs/enhanced_compare_summary.csv`
- `outputs/enhanced_walkforward_summary.csv`
- `outputs/enhanced_fee_stress_summary.csv`
- `outputs/walkthrough_enhanced_summary.json`
- `outputs/walkthrough_enhanced_signal_samples.csv`

## 9. 高级量化结论

增强版完成了本轮目标：减少震荡期交易、降低回撤、消除原始 `signal_reversal` 大额亏损，并让最近 walk-forward 区间从负转正。

但它仍不是可直接实盘的强 alpha。最大问题是 simple EMA crossover benchmark 在同数据、同手续费、同 pair 下总收益更高。下一步研究应该围绕两个方向：

- 让增强策略不要过度过滤长期趋势行情；
- 优化 `stale_loser`，避免把大量小亏损留给时间退出。

建议下一轮不要继续堆指标，而是做消融实验：ADX only、slope only、ATR breakout only、去掉 stale loser、放宽 breakout，逐个确认哪个组件真正贡献收益和风险改善。
