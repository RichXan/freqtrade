from datetime import datetime

import talib.abstract as ta
from freqtrade.strategy import DecimalParameter, IStrategy, IntParameter
from pandas import DataFrame


class EmaMomentumVolatilityStrategy(IStrategy):
    """
    EMA trend + momentum strategy with volatility-targeted leverage.

    The strategy is designed for BTC/ETH perpetual futures, while the signal
    logic can also be backtested on spot data by disabling short trading in
    the run configuration or by using a spot-only validation exchange.
    """

    timeframe = "6h"
    can_short = True
    process_only_new_candles = True
    use_exit_signal = True

    fast_ema = IntParameter(3, 10, default=5, space="buy")
    slow_ema = IntParameter(80, 150, default=120, space="buy")
    momentum_period = IntParameter(15, 30, default=20, space="buy")

    vol_window = IntParameter(40, 80, default=60, space="buy")
    target_vol = DecimalParameter(0.20, 0.50, default=0.35, decimals=2, space="buy")
    max_leverage = DecimalParameter(2.0, 4.0, default=3.0, decimals=1, space="buy")

    stoploss = -0.15
    trailing_stop = True
    trailing_stop_positive = 0.05
    trailing_stop_positive_offset = 0.08
    trailing_only_offset_is_reached = True

    minimal_roi = {
        "0": 0.20,
        "1440": 0.10,
        "4320": 0.05,
    }

    startup_candle_count = 150

    def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe["ema_fast"] = ta.EMA(dataframe, timeperiod=self.fast_ema.value)
        dataframe["ema_slow"] = ta.EMA(dataframe, timeperiod=self.slow_ema.value)
        dataframe["momentum"] = dataframe["close"].pct_change(self.momentum_period.value)
        dataframe["returns"] = dataframe["close"].pct_change()

        ann_factor = 365.0 * 4.0
        dataframe["realized_vol"] = (
            dataframe["returns"].rolling(window=self.vol_window.value).std() * (ann_factor**0.5)
        )

        dataframe["indicators_valid"] = (
            dataframe["ema_fast"].notna()
            & dataframe["ema_slow"].notna()
            & dataframe["momentum"].notna()
            & dataframe["realized_vol"].notna()
        )

        return dataframe

    def populate_entry_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        long_condition = (
            (dataframe["ema_fast"] > dataframe["ema_slow"])
            & (dataframe["momentum"] > 0)
            & dataframe["indicators_valid"]
            & (dataframe["volume"] > 0)
        )
        short_condition = (
            (dataframe["ema_fast"] < dataframe["ema_slow"])
            & (dataframe["momentum"] < 0)
            & dataframe["indicators_valid"]
            & (dataframe["volume"] > 0)
        )

        dataframe.loc[long_condition, ["enter_long", "enter_tag"]] = (
            1,
            "ema_bullish_momentum_positive",
        )
        dataframe.loc[short_condition, ["enter_short", "enter_tag"]] = (
            1,
            "ema_bearish_momentum_negative",
        )

        return dataframe

    def populate_exit_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        exit_long_condition = (
            ((dataframe["ema_fast"] < dataframe["ema_slow"]) | (dataframe["momentum"] < 0))
            & dataframe["indicators_valid"]
        )
        exit_short_condition = (
            ((dataframe["ema_fast"] > dataframe["ema_slow"]) | (dataframe["momentum"] > 0))
            & dataframe["indicators_valid"]
        )

        dataframe.loc[exit_long_condition, ["exit_long", "exit_tag"]] = (1, "signal_reversal")
        dataframe.loc[exit_short_condition, ["exit_short", "exit_tag"]] = (1, "signal_reversal")

        return dataframe

    def leverage(
        self,
        pair: str,
        current_time: datetime,
        current_rate: float,
        proposed_leverage: float,
        max_leverage: float,
        entry_tag: str | None,
        side: str,
        **kwargs,
    ) -> float:
        dataframe, _ = self.dp.get_analyzed_dataframe(pair=pair, timeframe=self.timeframe)

        if dataframe.empty or not bool(dataframe["indicators_valid"].iloc[-1]):
            return 1.0

        realized_vol = float(dataframe["realized_vol"].iloc[-1])
        if realized_vol <= 0.01:
            return 1.0

        target_leverage = float(self.target_vol.value) / realized_vol
        strategy_max = float(self.max_leverage.value)

        return max(1.0, min(strategy_max, max_leverage, target_leverage))

    def custom_stake_amount(
        self,
        pair: str,
        current_time: datetime,
        current_rate: float,
        proposed_stake: float,
        min_stake: float | None,
        max_stake: float,
        leverage: float,
        entry_tag: str | None,
        side: str,
        **kwargs,
    ) -> float:
        return proposed_stake
