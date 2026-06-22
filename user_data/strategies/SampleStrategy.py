# pragma pylint: disable=missing-docstring, invalid-name, pointless-string-statement
"""
SampleStrategy — Freqtrade örnek/başlangıç stratejisi (Binance Spot, 5m)

Bu strateji yalnızca bir BAŞLANGIÇ ŞABLONUDUR. Kâr garantisi vermez.
Gerçek parayla çalıştırmadan önce mutlaka backtest yapın ve mantığını
kendi risk yönetiminize göre uyarlayın.

Kullanılan indikatörler: RSI + EMA. Basit bir trend + momentum mantığı:
  - Giriş (long):  RSI aşırı satımdan yukarı dönerken ve fiyat EMA üstündeyse al
  - Çıkış:         RSI aşırı alım bölgesine girince sat

Dokümantasyon: https://www.freqtrade.io/en/stable/strategy-customization/
"""
from datetime import datetime
from typing import Optional

import talib.abstract as ta
from pandas import DataFrame

from freqtrade.strategy import IStrategy, IntParameter


class SampleStrategy(IStrategy):
    # Strateji arayüz versiyonu — yeni stratejiler için 3 kullanılır
    INTERFACE_VERSION = 3

    # Çalışma zaman dilimi
    timeframe = "5m"

    # Sadece yeni mum kapanışında işlem yap (daha az gürültü, daha gerçekçi backtest)
    process_only_new_candles = True

    # ROI tablosu: dakika -> hedef kâr oranı (zamanla azalan kâr al)
    minimal_roi = {
        "0": 0.04,
        "30": 0.02,
        "60": 0.01,
        "120": 0.0
    }

    # Sabit stoploss (-%10). Riski sınırlamak için kritik.
    stoploss = -0.10

    # Trailing stop (takip eden zarar durdurma)
    trailing_stop = True
    trailing_stop_positive = 0.01
    trailing_stop_positive_offset = 0.02
    trailing_only_offset_is_reached = True

    # Çıkış sinyali aktif
    use_exit_signal = True
    exit_profit_only = False
    ignore_roi_if_entry_signal = False

    # İndikatörler için gereken minimum mum sayısı
    startup_candle_count: int = 50

    # Hyperopt ile optimize edilebilir parametreler
    buy_rsi = IntParameter(20, 40, default=30, space="buy")
    sell_rsi = IntParameter(60, 80, default=70, space="sell")

    def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        """Teknik indikatörleri hesapla ve dataframe'e ekle."""
        dataframe["rsi"] = ta.RSI(dataframe, timeperiod=14)
        dataframe["ema_fast"] = ta.EMA(dataframe, timeperiod=9)
        dataframe["ema_slow"] = ta.EMA(dataframe, timeperiod=21)
        return dataframe

    def populate_entry_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        """Alış (long giriş) sinyallerini üret."""
        dataframe.loc[
            (
                (dataframe["rsi"] > self.buy_rsi.value)
                & (dataframe["rsi"].shift(1) <= self.buy_rsi.value)  # RSI aşağıdan yukarı kesişim
                & (dataframe["ema_fast"] > dataframe["ema_slow"])     # kısa vadeli yükseliş trendi
                & (dataframe["volume"] > 0)                            # geçerli mum
            ),
            "enter_long",
        ] = 1
        return dataframe

    def populate_exit_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        """Satış (long çıkış) sinyallerini üret."""
        dataframe.loc[
            (
                (dataframe["rsi"] > self.sell_rsi.value)  # aşırı alım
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
        """Varsayılan stoploss'u kullan. Özelleştirmek için burayı düzenleyin."""
        return None
