# pragma pylint: disable=missing-docstring, invalid-name, pointless-string-statement
"""
SampleStrategy — Freqtrade stratejisi (Binance Spot)

ÖNEMLİ: Bu stratejinin tüm ayarlanabilir parametreleri
`user_data/strategy_params.json` dosyasından okunur. Web arayüzünden
bu dosyayı düzenleyip botu yeniden başlattığınızda yeni değerler geçerli olur.

Mantık (RSI + EMA): RSI aşırı satımdan yukarı dönerken ve kısa EMA uzun EMA'nın
üstündeyken al; RSI aşırı alım bölgesine girince sat.

Kâr garantisi VERMEZ — gerçek parayla çalıştırmadan önce mutlaka backtest yapın.
Dokümantasyon: https://www.freqtrade.io/en/stable/strategy-customization/
"""
import json
import os
from datetime import datetime
from typing import Optional

import talib.abstract as ta
from pandas import DataFrame

from freqtrade.strategy import IStrategy


# --- Parametreleri JSON dosyasından yükle (arayüzden düzenlenebilir) ---
_PARAMS_FILE = os.path.join(os.path.dirname(__file__), "..", "strategy_params.json")


def _load_params() -> dict:
    """strategy_params.json dosyasını oku; yoksa güvenli varsayılanlara düş."""
    defaults = {
        "timeframe": "1m",
        "rsi_period": 14,
        "ema_fast_period": 9,
        "ema_slow_period": 21,
        "buy_rsi": 30,
        "sell_rsi": 70,
        "stoploss": -0.10,
        "minimal_roi": {"0": 0.04, "30": 0.02, "60": 0.01, "120": 0.0},
        "trailing_stop": True,
        "trailing_stop_positive": 0.01,
        "trailing_stop_positive_offset": 0.02,
        "trailing_only_offset_is_reached": True,
    }
    try:
        with open(_PARAMS_FILE, "r", encoding="utf-8") as f:
            defaults.update(json.load(f))
    except (FileNotFoundError, json.JSONDecodeError):
        pass
    return defaults


_P = _load_params()


class SampleStrategy(IStrategy):
    INTERFACE_VERSION = 3

    # --- JSON'dan gelen ayarlar ---
    timeframe = _P["timeframe"]
    minimal_roi = _P["minimal_roi"]
    stoploss = float(_P["stoploss"])

    trailing_stop = bool(_P["trailing_stop"])
    trailing_stop_positive = float(_P["trailing_stop_positive"])
    trailing_stop_positive_offset = float(_P["trailing_stop_positive_offset"])
    trailing_only_offset_is_reached = bool(_P["trailing_only_offset_is_reached"])

    # İndikatör periyotları (populate_indicators içinde kullanılır)
    rsi_period = int(_P["rsi_period"])
    ema_fast_period = int(_P["ema_fast_period"])
    ema_slow_period = int(_P["ema_slow_period"])
    buy_rsi = int(_P["buy_rsi"])
    sell_rsi = int(_P["sell_rsi"])

    # --- Sabit davranışlar ---
    process_only_new_candles = True
    use_exit_signal = True
    exit_profit_only = False
    ignore_roi_if_entry_signal = False
    startup_candle_count: int = 50

    def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe["rsi"] = ta.RSI(dataframe, timeperiod=self.rsi_period)
        dataframe["ema_fast"] = ta.EMA(dataframe, timeperiod=self.ema_fast_period)
        dataframe["ema_slow"] = ta.EMA(dataframe, timeperiod=self.ema_slow_period)
        return dataframe

    def populate_entry_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe.loc[
            (
                (dataframe["rsi"] > self.buy_rsi)
                & (dataframe["rsi"].shift(1) <= self.buy_rsi)   # RSI aşağıdan yukarı kesişim
                & (dataframe["ema_fast"] > dataframe["ema_slow"])  # kısa vadeli yükseliş
                & (dataframe["volume"] > 0)
            ),
            "enter_long",
        ] = 1
        return dataframe

    def populate_exit_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe.loc[
            (
                (dataframe["rsi"] > self.sell_rsi)  # aşırı alım
                & (dataframe["volume"] > 0)
            ),
            "exit_long",
        ] = 1
        return dataframe

    def custom_stoploss(
        self,
        pair: str,
        trade,
        current_time: datetime,
        current_rate: float,
        current_profit: float,
        after_fill: bool,
        **kwargs,
    ) -> Optional[float]:
        return None
