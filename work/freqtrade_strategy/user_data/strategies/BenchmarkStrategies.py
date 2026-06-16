import talib.abstract as ta
from freqtrade.strategy import IStrategy
from pandas import DataFrame


class _BenchmarkBase:
    timeframe = "6h"
    process_only_new_candles = True
    use_exit_signal = True
    stoploss = -0.99
    minimal_roi = {"0": 10.0}
    startup_candle_count = 150


class HoldTrendBenchmarkStrategy(_BenchmarkBase, IStrategy):
    """
    Long-only hold-style benchmark.

    Enters once the instrument is above its slow EMA and otherwise relies on
    force-exit at the end of the backtest. This is a practical Freqtrade proxy
    for a buy-and-hold reference under the same pair universe.
    """

    can_short = False

    def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        if "ema_slow" not in dataframe:
            dataframe["ema_slow"] = ta.EMA(dataframe, timeperiod=120)
        return dataframe

    def populate_entry_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe.loc[
            (dataframe["close"] > dataframe["ema_slow"]) & (dataframe["volume"] > 0),
            "enter_long",
        ] = 1
        return dataframe

    def populate_exit_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        return dataframe


class SimpleEmaCrossoverBenchmarkStrategy(_BenchmarkBase, IStrategy):
    can_short = True

    def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        if "ema_fast" not in dataframe:
            dataframe["ema_fast"] = ta.EMA(dataframe, timeperiod=5)
        if "ema_slow" not in dataframe:
            dataframe["ema_slow"] = ta.EMA(dataframe, timeperiod=120)
        return dataframe

    def populate_entry_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe.loc[
            (dataframe["ema_fast"] > dataframe["ema_slow"]) & (dataframe["volume"] > 0),
            ["enter_long", "enter_tag"],
        ] = (1, "ema_cross_long")
        dataframe.loc[
            (dataframe["ema_fast"] < dataframe["ema_slow"]) & (dataframe["volume"] > 0),
            ["enter_short", "enter_tag"],
        ] = (1, "ema_cross_short")
        return dataframe

    def populate_exit_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe.loc[
            dataframe["ema_fast"] < dataframe["ema_slow"],
            ["exit_long", "exit_tag"],
        ] = (1, "ema_cross_exit_long")
        dataframe.loc[
            dataframe["ema_fast"] > dataframe["ema_slow"],
            ["exit_short", "exit_tag"],
        ] = (1, "ema_cross_exit_short")
        return dataframe


class PureMomentumBenchmarkStrategy(_BenchmarkBase, IStrategy):
    can_short = True
    momentum_period = 20

    def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        if "momentum" not in dataframe:
            dataframe["momentum"] = dataframe["close"].pct_change(self.momentum_period)
        return dataframe

    def populate_entry_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe.loc[
            (dataframe["momentum"] > 0) & (dataframe["volume"] > 0),
            ["enter_long", "enter_tag"],
        ] = (1, "momentum_long")
        dataframe.loc[
            (dataframe["momentum"] < 0) & (dataframe["volume"] > 0),
            ["enter_short", "enter_tag"],
        ] = (1, "momentum_short")
        return dataframe

    def populate_exit_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe.loc[
            dataframe["momentum"] < 0,
            ["exit_long", "exit_tag"],
        ] = (1, "momentum_exit_long")
        dataframe.loc[
            dataframe["momentum"] > 0,
            ["exit_short", "exit_tag"],
        ] = (1, "momentum_exit_short")
        return dataframe
