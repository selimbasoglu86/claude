#!/usr/bin/env python3
"""
Binance'te belirli gün sayısında belirli yüzdeden fazla artan USDT spot
çiftlerini bulur.

Varsayılan: son 5 günde %50 ve üzeri artanlar.

Kullanım:
    python scan_top_gainers.py                       # ekrana yazdır
    python scan_top_gainers.py --json pairs.json     # sonucu JSON'a kaydet
    python scan_top_gainers.py --days 5 --threshold 50 --top 200 --limit 30

Çıktı JSON formatı:
    {"pairs": ["FOO/USDT", ...],
     "details": [{"pair": "FOO/USDT", "change_pct": 73.4, "quote_volume": ...}]}
"""
import argparse
import json
import sys
import time
from urllib.request import urlopen, Request
from urllib.error import URLError, HTTPError

BINANCE_BASE = "https://api.binance.com"

# Kaldıraçlı tokenler ve stablecoin'ler taranmaz
_EXCLUDE_SUBSTR = ("UP", "DOWN", "BULL", "BEAR")
_STABLES = {"USDC", "BUSD", "TUSD", "FDUSD", "DAI", "USDP", "EUR", "TRY", "GBP", "BRL", "USDT"}


def _get_json(url: str, timeout: int = 15):
    req = Request(url, headers={"User-Agent": "freqtrade-scanner/1.0"})
    with urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def get_usdt_symbols() -> set:
    """İşleme açık (TRADING) tüm USDT spot çiftlerinin sembollerini döndürür."""
    info = _get_json(f"{BINANCE_BASE}/api/v3/exchangeInfo")
    symbols = set()
    for s in info.get("symbols", []):
        if (
            s.get("quoteAsset") == "USDT"
            and s.get("status") == "TRADING"
            and s.get("isSpotTradingAllowed", False)
        ):
            base = s.get("baseAsset", "")
            if base in _STABLES:
                continue
            if any(x in base for x in _EXCLUDE_SUBSTR):
                continue
            symbols.add(s["symbol"])
    return symbols


def rank_by_volume(symbols: set, top: int) -> list:
    """24 saatlik hacme göre sembolleri sıralayıp en yüksek `top` tanesini döndürür.

    Çok sayıda klines isteği atmamak için sadece en likit çiftleri tararız.
    """
    tickers = _get_json(f"{BINANCE_BASE}/api/v3/ticker/24hr")
    rows = [
        (t["symbol"], float(t.get("quoteVolume", 0.0)))
        for t in tickers
        if t.get("symbol") in symbols
    ]
    rows.sort(key=lambda r: r[1], reverse=True)
    return rows[:top]


def change_over_days(symbol: str, days: int) -> float:
    """`days` gün önceki açılış fiyatına göre yüzde değişimi döndürür."""
    limit = days + 1
    url = f"{BINANCE_BASE}/api/v3/klines?symbol={symbol}&interval=1d&limit={limit}"
    klines = _get_json(url)
    if len(klines) < 2:
        return 0.0
    ref_open = float(klines[0][1])     # ~days gün önceki açılış
    last_close = float(klines[-1][4])  # güncel kapanış
    if ref_open <= 0:
        return 0.0
    return (last_close - ref_open) / ref_open * 100.0


def scan(days: int, threshold: float, top: int, limit: int, sleep: float = 0.05) -> dict:
    symbols = get_usdt_symbols()
    ranked = rank_by_volume(symbols, top)

    details = []
    for symbol, quote_vol in ranked:
        try:
            change = change_over_days(symbol, days)
        except (URLError, HTTPError, ValueError, KeyError, IndexError):
            continue
        if change >= threshold:
            base = symbol[:-4]  # USDT son ek
            details.append(
                {
                    "pair": f"{base}/USDT",
                    "symbol": symbol,
                    "change_pct": round(change, 2),
                    "quote_volume": round(quote_vol, 2),
                }
            )
        time.sleep(sleep)  # nazik rate-limit

    details.sort(key=lambda d: d["change_pct"], reverse=True)
    if limit > 0:
        details = details[:limit]
    return {"pairs": [d["pair"] for d in details], "details": details}


def main():
    p = argparse.ArgumentParser(description="Binance top gainers tarayıcı")
    p.add_argument("--days", type=int, default=5, help="kaç günlük değişim (varsayılan 5)")
    p.add_argument("--threshold", type=float, default=50.0, help="min yüzde artış (varsayılan 50)")
    p.add_argument("--top", type=int, default=200, help="hacme göre taranacak çift sayısı")
    p.add_argument("--limit", type=int, default=30, help="sonuçta tutulacak max çift (0=hepsi)")
    p.add_argument("--json", dest="json_out", default="", help="sonucu bu dosyaya yaz")
    args = p.parse_args()

    try:
        result = scan(args.days, args.threshold, args.top, args.limit)
    except (URLError, HTTPError) as e:
        print(f"HATA: Binance API'sine erişilemedi: {e}", file=sys.stderr)
        sys.exit(1)

    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8") as f:
            json.dump(result, f, indent=2, ensure_ascii=False)
        print(f"{len(result['pairs'])} çift bulundu -> {args.json_out}")
    else:
        for d in result["details"]:
            print(f"{d['pair']:<16} +{d['change_pct']:.1f}%  (hacim: {d['quote_volume']:,.0f} USDT)")
        print(f"\nToplam {len(result['pairs'])} çift son {args.days} günde %{args.threshold:.0f}+ arttı.")


if __name__ == "__main__":
    main()
