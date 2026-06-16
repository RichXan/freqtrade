from __future__ import annotations

import math
from datetime import datetime
from typing import Any

import talib.abstract as ta
from freqtrade.strategy import IStrategy
from pandas import DataFrame


class EnhancedEmaMomentumStrategy(IStrategy):
    """
    BTC/ETH 6h trend-momentum strategy with trend-quality filters.

    This strategy intentionally keeps pair-specific profiles inside the class
    instead of hyperoptimizing broad ranges. The goal is robust validation
    against baselines, not in-sample curve fitting.
    """

    timeframe = "6h"
    can_short = True
    process_only_new_candles = True
    use_exit_signal = True

    fast_ema_period = 5
    slow_ema_period = 120
    momentum_period = 20
    vol_window = 60
    adx_period = 14
    atr_period = 14
    slope_period = 10
    breakout_window = 20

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

    PAIR_PROFILES = {
        "BTC/USDT:USDT": {
            "adx_min": 18.0,
            "adx_exit": 14.0,
            "ema_slope_min": 0.0030,
            "momentum_entry": 0.0050,
            "atr_breakout_mult": 0.20,
            "atr_exit_mult": 1.20,
            "target_vol": 0.35,
            "max_leverage": 3.0,
            "min_stake_mult": 0.25,
            "max_stake_mult": 1.60,
            "vol_min": 0.08,
            "vol_max": 1.30,
            "momentum_fade_profit": 0.02,
            "stale_loss_threshold": -0.01,
            "stale_candles": 16,
        },
        "ETH/USDT:USDT": {
            "adx_min": 20.0,
            "adx_exit": 15.0,
            "ema_slope_min": 0.0040,
            "momentum_entry": 0.0075,
            "atr_breakout_mult": 0.25,
            "atr_exit_mult": 1.35,
            "target_vol": 0.32,
            "max_leverage": 3.0,
            "min_stake_mult": 0.20,
            "max_stake_mult": 1.50,
            "vol_min": 0.10,
            "vol_max": 1.60,
            "momentum_fade_profit": 0.025,
            "stale_loss_threshold": -0.012,
            "stale_candles": 14,
        },
    }

    DEFAULT_PROFILE = PAIR_PROFILES["BTC/USDT:USDT"]

    def profile_for_pair(self, pair: str | None) -> dict[str, float]:
        if pair and pair in self.PAIR_PROFILES:
            return self.PAIR_PROFILES[pair]
        return self.DEFAULT_PROFILE

    def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        profile = self.profile_for_pair(metadata.get("pair"))

        dataframe["ema_fast"] = ta.EMA(dataframe, timeperiod=self.fast_ema_period)
        dataframe["ema_slow"] = ta.EMA(dataframe, timeperiod=self.slow_ema_period)
        dataframe["momentum"] = dataframe["close"].pct_change(self.momentum_period)
        dataframe["returns"] = dataframe["close"].pct_change()
        dataframe["adx"] = ta.ADX(dataframe, timeperiod=self.adx_period)
        dataframe["atr"] = ta.ATR(dataframe, timeperiod=self.atr_period)
        dataframe["ema_slow_slope"] = dataframe["ema_slow"].pct_change(self.slope_period)

        ann_factor = 365.0 * 4.0
        dataframe["realized_vol"] = (
            dataframe["returns"].rolling(window=self.vol_window).std() * math.sqrt(ann_factor)
        )

        rolling_high = dataframe["high"].rolling(self.breakout_window).max().shift(1)
        rolling_low = dataframe["low"].rolling(self.breakout_window).min().shift(1)
        dataframe["long_breakout_level"] = rolling_high - (
            dataframe["atr"] * profile["atr_breakout_mult"]
        )
        dataframe["short_breakout_level"] = rolling_low + (
            dataframe["atr"] * profile["atr_breakout_mult"]
        )

        dataframe["tradable_volatility"] = (
            (dataframe["realized_vol"] >= profile["vol_min"])
            & (dataframe["realized_vol"] <= profile["vol_max"])
        )
        dataframe["indicators_valid"] = (
            dataframe["ema_fast"].notna()
            & dataframe["ema_slow"].notna()
            & dataframe["momentum"].notna()
            & dataframe["realized_vol"].notna()
            & dataframe["adx"].notna()
            & dataframe["atr"].notna()
            & dataframe["ema_slow_slope"].notna()
            & dataframe["long_breakout_level"].notna()
            & dataframe["short_breakout_level"].notna()
            & dataframe["tradable_volatility"]
        )

        return dataframe

    def populate_entry_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        profile = self.profile_for_pair(metadata.get("pair"))

        long_condition = (
            (dataframe["ema_fast"] > dataframe["ema_slow"])
            & (dataframe["momentum"] >= profile["momentum_entry"])
            & (dataframe["adx"] >= profile["adx_min"])
            & (dataframe["ema_slow_slope"] >= profile["ema_slope_min"])
            & (dataframe["close"] >= dataframe["long_breakout_level"])
            & dataframe["indicators_valid"]
            & (dataframe["volume"] > 0)
        )
        short_condition = (
            (dataframe["ema_fast"] < dataframe["ema_slow"])
            & (dataframe["momentum"] <= -profile["momentum_entry"])
            & (dataframe["adx"] >= profile["adx_min"])
            & (dataframe["ema_slow_slope"] <= -profile["ema_slope_min"])
            & (dataframe["close"] <= dataframe["short_breakout_level"])
            & dataframe["indicators_valid"]
            & (dataframe["volume"] > 0)
        )

        dataframe.loc[long_condition, ["enter_long", "enter_tag"]] = (
            1,
            "enhanced_trend_long",
        )
        dataframe.loc[short_condition, ["enter_short", "enter_tag"]] = (
            1,
            "enhanced_trend_short",
        )

        return dataframe

    def populate_exit_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        profile = self.profile_for_pair(metadata.get("pair"))

        long_atr_breakdown = (
            (dataframe["close"] < (dataframe["ema_slow"] - dataframe["atr"] * profile["atr_exit_mult"]))
            & dataframe["indicators_valid"]
        )
        short_atr_breakdown = (
            (dataframe["close"] > (dataframe["ema_slow"] + dataframe["atr"] * profile["atr_exit_mult"]))
            & dataframe["indicators_valid"]
        )
        long_quality_failure = (
            (dataframe["adx"] < profile["adx_exit"])
            & (dataframe["ema_slow_slope"] < profile["ema_slope_min"] * 0.5)
            & (dataframe["momentum"] < 0)
            & dataframe["indicators_valid"]
        )
        short_quality_failure = (
            (dataframe["adx"] < profile["adx_exit"])
            & (dataframe["ema_slow_slope"] > -profile["ema_slope_min"] * 0.5)
            & (dataframe["momentum"] > 0)
            & dataframe["indicators_valid"]
        )

        dataframe.loc[long_atr_breakdown, ["exit_long", "exit_tag"]] = (
            1,
            "atr_breakdown_long",
        )
        dataframe.loc[short_atr_breakdown, ["exit_short", "exit_tag"]] = (
            1,
            "atr_breakdown_short",
        )
        dataframe.loc[long_quality_failure, ["exit_long", "exit_tag"]] = (
            1,
            "trend_quality_failure_long",
        )
        dataframe.loc[short_quality_failure, ["exit_short", "exit_tag"]] = (
            1,
            "trend_quality_failure_short",
        )

        return dataframe

    def custom_exit(
        self,
        pair: str,
        trade: Any,
        current_time: datetime,
        current_rate: float,
        current_profit: float,
        **kwargs,
    ) -> str | None:
        profile = self.profile_for_pair(pair)
        dataframe, _ = self.dp.get_analyzed_dataframe(pair, self.timeframe)
        if dataframe.empty or not bool(dataframe["indicators_valid"].iloc[-1]):
            return None

        momentum = float(dataframe["momentum"].iloc[-1])
        if current_profit >= profile["momentum_fade_profit"]:
            if trade.is_short and momentum >= 0:
                return "momentum_fade_profit_short"
            if not trade.is_short and momentum <= 0:
                return "momentum_fade_profit_long"

        trade_age = self._trade_age_candles(trade.open_date_utc, current_time)
        if (
            current_profit <= profile["stale_loss_threshold"]
            and trade_age >= profile["stale_candles"]
        ):
            return "stale_loser"

        return None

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
        profile = self.profile_for_pair(pair)
        realized_vol = self._latest_realized_vol(pair)
        if realized_vol is None:
            return 1.0

        risk_ratio = profile["target_vol"] / realized_vol
        if risk_ratio <= 1.0:
            return 1.0

        target_leverage = math.sqrt(risk_ratio)
        return max(1.0, min(profile["max_leverage"], max_leverage, target_leverage))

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
        profile = self.profile_for_pair(pair)
        realized_vol = self._latest_realized_vol(pair)
        if realized_vol is None:
            return proposed_stake

        risk_ratio = profile["target_vol"] / realized_vol
        if risk_ratio >= 1.0:
            stake_multiplier = math.sqrt(risk_ratio)
        else:
            stake_multiplier = risk_ratio

        stake_multiplier = max(
            profile["min_stake_mult"],
            min(profile["max_stake_mult"], stake_multiplier),
        )
        stake = proposed_stake * stake_multiplier
        if min_stake is not None:
            stake = max(min_stake, stake)
        return min(max_stake, stake)

    def _latest_realized_vol(self, pair: str) -> float | None:
        dataframe, _ = self.dp.get_analyzed_dataframe(pair=pair, timeframe=self.timeframe)
        if dataframe.empty or not bool(dataframe["indicators_valid"].iloc[-1]):
            return None

        realized_vol = float(dataframe["realized_vol"].iloc[-1])
        if not math.isfinite(realized_vol) or realized_vol <= 0.01:
            return None
        return realized_vol

    def _trade_age_candles(self, open_date: datetime, current_time: datetime) -> float:
        try:
            age_seconds = (current_time - open_date).total_seconds()
        except TypeError:
            age_seconds = (
                current_time.replace(tzinfo=None) - open_date.replace(tzinfo=None)
            ).total_seconds()
        return age_seconds / (6 * 60 * 60)
