# Freqtrade BTC/ETH 策略实现与验证报告

生成时间：2026-06-11  
验证交易所：OKX USDT 永续合约  
验证镜像：freqtradeorg/freqtrade:develop  
策略文件：`/home/xan/freqtrade/user_data/strategies/EmaMomentumVolatilityStrategy.py`

## 1. 实现结果

已按设计文档实现 `EmaMomentumVolatilityStrategy`，用于 BTC/USDT:USDT 与 ETH/USDT:USDT 的 6h 趋势动量策略。

核心规则：

- 快慢均线：EMA(5) / EMA(120)
- 动量：20 根 K 线百分比变化
- 年化波动率：60 根收益率 rolling std * sqrt(365 * 4)
- 做多：EMA(5) > EMA(120) 且 momentum > 0
- 做空：EMA(5) < EMA(120) 且 momentum < 0
- 多单退出：EMA(5) < EMA(120) 或 momentum < 0
- 空单退出：EMA(5) > EMA(120) 或 momentum > 0
- 杠杆：target_vol / realized_vol，裁剪到 1x - 3x
- 止损：-15%
- 移动止盈：5%，offset 8%
- ROI：0 分钟 20%，1440 分钟 10%，4320 分钟 5%
- startup_candle_count：150
- 交易模式：futures / isolated

由于 Binance global API 当前从本机网络返回地理限制 451，本次验证使用 OKX futures。OKX 配置中加入了 `fetchMarkets: ["swap"]`，用于避开 OKX markets 加载时的异常市场数据问题。

## 2. 文件位置

- WSL 策略：`/home/xan/freqtrade/user_data/strategies/EmaMomentumVolatilityStrategy.py`
- WSL OKX 回测配置：`/home/xan/freqtrade/user_data/config_okx_futures_backtest.json`
- 本地测试工程：`work/freqtrade_strategy`
- Walk-through 摘要：`outputs/walkthrough_summary.json`
- Walk-through 样本：`outputs/walkthrough_signal_samples.csv`

## 3. 验证结果

已完成以下验证：

- 单元测试：通过，4 个测试全部 OK
- Freqtrade 策略加载：通过，`list-strategies` 识别策略状态 OK
- OKX futures 行情下载：通过，BTC/ETH 6h 数据下载成功
- 完整回测：通过
- 三段 walk-forward 回测：通过
- 信号级 walk-through 验证：通过，所有入场/出场信号 mismatch 均为 0

## 4. 完整回测

时间范围：2023-06-20 12:00:00 至 2026-06-10 00:00:00  
初始资金：10000 USDT  
最终资金：10106.8144 USDT

| 指标 | 结果 |
|---|---:|
| 总交易数 | 729 |
| 绝对收益 | 106.8144 USDT |
| 总收益率 | 1.07% |
| CAGR | 0.36% |
| Sharpe | 0.43 |
| Sortino | 0.76 |
| Calmar | 1.72 |
| Profit factor | 1.10 |
| 最大回撤 | 1.09% |
| 胜率 | 38.00% |

## 5. Walk-forward 回测

| 区间 | 实际回测起止 | 交易数 | 收益 | CAGR | Sharpe | 最大回撤 | 胜率 |
|---|---|---:|---:|---:|---:|---:|---:|
| 20230514-20240514 | 2023-06-20 12:00 -> 2024-05-14 00:00 | 201 | +0.98% | +1.09% | 1.41 | 0.66% | 37.31% |
| 20240514-20250514 | 2024-05-14 00:00 -> 2025-05-14 00:00 | 254 | +0.65% | +0.65% | 0.69 | 0.48% | 40.55% |
| 20250514-20260610 | 2025-05-14 00:00 -> 2026-06-10 00:00 | 277 | -0.58% | -0.54% | -0.69 | 1.11% | 35.74% |

结论：前两段为正收益，最近一段转为负收益，说明该趋势动量规则在最近一年表现退化，需要继续调参或增加市场状态过滤。

## 6. Walk-through 信号验证

逐 pair 重新计算指标与信号公式，并与策略输出列对比。

| Pair | K 线数 | 有效指标行 | 多头入场 | 空头入场 | 多头退出 | 空头退出 | mismatch |
|---|---:|---:|---:|---:|---:|---:|---:|
| BTC/USDT:USDT | 4497 | 4378 | 1747 | 1391 | 2631 | 2987 | 0 |
| ETH/USDT:USDT | 4497 | 4378 | 1408 | 1553 | 2970 | 2825 | 0 |

结论：策略中的 EMA、momentum、入场和出场条件与设计文档一致。

## 7. 注意事项

- Binance global 在当前网络下不可用，接口返回地理限制；因此本次没有使用 Binance 做验证。
- OKX 回测可运行，但日志中有 OKX leverage tier 的 `Parameter uly error` 警告；回测已完成，不过实盘前建议再用小资金 dry-run 检查杠杆与交易所限制。
- OKX funding rate 历史数据只下载到了较近区间，早期 funding 数据不完整；本次策略主体依赖 OHLCV，影响有限，但 futures 回测结果仍应保守看待。
- 当前 WSL 里的 Docker integration 之前处于不可用状态；本次验证实际通过 Windows Docker 完成。若要在 WSL 内直接运行，需要在 Docker Desktop 中重新启用 Ubuntu 的 WSL integration。
