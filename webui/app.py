#!/usr/bin/env python3
"""
Freqtrade için sade + grafikli web arayüzü.

Özellikler:
  - Alım/satım işlemlerini ve kâr/zarar grafiğini takip et (sqlite'tan okur)
  - Strateji parametrelerini düzenle ve botu yeniden başlat
  - Binance'te son 5 günde %50+ artan coinleri bul ve 1m veriyle backtest yap

Botla iletişim docker üzerinden yapılır (docker.sock mount edilir).
"""
import json
import os
import sqlite3
import subprocess
import threading
import time
from datetime import datetime, timedelta, timezone
from glob import glob

from flask import Flask, jsonify, redirect, render_template, request, url_for

app = Flask(__name__)

USER_DATA = os.environ.get("USER_DATA_DIR", "/app/user_data")
SCRIPTS_DIR = os.environ.get("SCRIPTS_DIR", "/app/scripts")
PARAMS_FILE = os.path.join(USER_DATA, "strategy_params.json")
BACKTEST_PAIRS_FILE = os.path.join(USER_DATA, "backtest_pairs.json")
FREQTRADE_CONTAINER = os.environ.get("FREQTRADE_CONTAINER", "freqtrade")
STRATEGY = os.environ.get("STRATEGY", "SampleStrategy")

# Arka planda çalışan backtest işinin durumu
_JOB = {"running": False, "log": "", "result": None, "started": None}
_JOB_LOCK = threading.Lock()


# ----------------------------- yardımcılar -----------------------------
def _find_db():
    """En güncel freqtrade sqlite veritabanını bul (dry-run veya canlı)."""
    candidates = glob(os.path.join(USER_DATA, "*.sqlite"))
    if not candidates:
        return None
    return max(candidates, key=os.path.getmtime)


def _query_trades():
    """Trades tablosunu read-only oku. Bot yazarken kilitlenmeyi önler."""
    db = _find_db()
    if not db:
        return []
    uri = f"file:{db}?mode=ro"
    try:
        con = sqlite3.connect(uri, uri=True, timeout=5)
        con.row_factory = sqlite3.Row
        cur = con.execute(
            """
            SELECT pair, is_open, open_date, close_date, open_rate, close_rate,
                   amount, stake_amount, close_profit, close_profit_abs, exit_reason
            FROM trades
            ORDER BY open_date DESC
            """
        )
        rows = [dict(r) for r in cur.fetchall()]
        con.close()
        return rows
    except sqlite3.Error:
        return []


def _docker(args, timeout=900):
    """Verilen docker komutunu çalıştır, (rc, output) döndür."""
    try:
        proc = subprocess.run(
            ["docker", *args],
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        return proc.returncode, proc.stdout + proc.stderr
    except FileNotFoundError:
        return 127, "docker komutu bulunamadı (docker.sock mount edili mi?)"
    except subprocess.TimeoutExpired:
        return 124, "Komut zaman aşımına uğradı."


def _append_log(text):
    with _JOB_LOCK:
        _JOB["log"] += text


# ----------------------------- sayfalar -----------------------------
@app.route("/")
def dashboard():
    return render_template("dashboard.html", strategy=STRATEGY)


@app.route("/params", methods=["GET", "POST"])
def params_page():
    if request.method == "POST":
        try:
            with open(PARAMS_FILE, "r", encoding="utf-8") as f:
                current = json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            current = {}

        # Form alanlarını uygun tiplere çevir
        def fnum(key, cast):
            if key in request.form and request.form[key] != "":
                try:
                    current[key] = cast(request.form[key])
                except ValueError:
                    pass

        current["timeframe"] = request.form.get("timeframe", current.get("timeframe", "1m"))
        fnum("max_open_trades", int)
        fnum("stake_amount", float)
        fnum("rsi_period", int)
        fnum("ema_fast_period", int)
        fnum("ema_slow_period", int)
        fnum("buy_rsi", int)
        fnum("sell_rsi", int)
        fnum("stoploss", float)
        fnum("trailing_stop_positive", float)
        fnum("trailing_stop_positive_offset", float)
        current["trailing_stop"] = "trailing_stop" in request.form
        current["trailing_only_offset_is_reached"] = (
            "trailing_only_offset_is_reached" in request.form
        )

        # minimal_roi ham JSON metni olarak alınır
        roi_raw = request.form.get("minimal_roi", "")
        if roi_raw.strip():
            try:
                current["minimal_roi"] = json.loads(roi_raw)
            except json.JSONDecodeError:
                pass

        with open(PARAMS_FILE, "w", encoding="utf-8") as f:
            json.dump(current, f, indent=4, ensure_ascii=False)

        return redirect(url_for("params_page", saved=1))

    try:
        with open(PARAMS_FILE, "r", encoding="utf-8") as f:
            params = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        params = {}
    return render_template(
        "params.html",
        params=params,
        roi_json=json.dumps(params.get("minimal_roi", {}), indent=2),
        saved=request.args.get("saved"),
    )


@app.route("/backtest")
def backtest_page():
    return render_template("backtest.html", strategy=STRATEGY)


# ----------------------------- API -----------------------------
@app.route("/api/trades")
def api_trades():
    return jsonify(_query_trades())


@app.route("/api/summary")
def api_summary():
    trades = _query_trades()
    closed = [t for t in trades if not t["is_open"]]
    open_trades = [t for t in trades if t["is_open"]]
    profit_abs = sum((t["close_profit_abs"] or 0) for t in closed)
    wins = sum(1 for t in closed if (t["close_profit_abs"] or 0) > 0)
    win_rate = (wins / len(closed) * 100) if closed else 0
    return jsonify(
        {
            "open_count": len(open_trades),
            "closed_count": len(closed),
            "total_profit_abs": round(profit_abs, 4),
            "win_rate": round(win_rate, 1),
        }
    )


@app.route("/api/equity")
def api_equity():
    """Kapanan işlemlerin kümülatif kâr/zarar serisi (grafik için)."""
    closed = [t for t in _query_trades() if not t["is_open"] and t["close_date"]]
    closed.sort(key=lambda t: t["close_date"])
    series, cum = [], 0.0
    for t in closed:
        cum += t["close_profit_abs"] or 0
        series.append({"x": t["close_date"], "y": round(cum, 4)})
    return jsonify(series)


@app.route("/api/restart", methods=["POST"])
def api_restart():
    rc, out = _docker(["restart", FREQTRADE_CONTAINER], timeout=60)
    return jsonify({"ok": rc == 0, "output": out})


@app.route("/api/backtest/run", methods=["POST"])
def api_backtest_run():
    with _JOB_LOCK:
        if _JOB["running"]:
            return jsonify({"ok": False, "error": "Zaten bir backtest çalışıyor."}), 409
        _JOB.update({"running": True, "log": "", "result": None,
                     "started": datetime.now(timezone.utc).isoformat()})

    cfg = request.get_json(silent=True) or {}
    days = int(cfg.get("days", 5))
    threshold = float(cfg.get("threshold", 50))
    top = int(cfg.get("top", 200))
    limit = int(cfg.get("limit", 30))

    t = threading.Thread(target=_run_backtest_job, args=(days, threshold, top, limit), daemon=True)
    t.start()
    return jsonify({"ok": True})


@app.route("/api/backtest/status")
def api_backtest_status():
    with _JOB_LOCK:
        return jsonify(dict(_JOB))


def _run_backtest_job(days, threshold, top, limit):
    try:
        # 1) Coin tarama
        _append_log(f"[1/3] Son {days} günde %{threshold:.0f}+ artan coinler taranıyor...\n")
        rc, out = _docker(
            ["exec", FREQTRADE_CONTAINER, "python",
             "/freqtrade/scripts/scan_top_gainers.py",
             "--days", str(days), "--threshold", str(threshold),
             "--top", str(top), "--limit", str(limit),
             "--json", "/freqtrade/user_data/backtest_pairs.json"],
            timeout=600,
        )
        _append_log(out + "\n")
        if rc != 0:
            # webui container içinden de deneyelim (docker exec başarısızsa)
            _append_log("Container içi tarama başarısız, webui üzerinden deneniyor...\n")
            rc, out = _run_scan_local(days, threshold, top, limit)
            _append_log(out + "\n")
            if rc != 0:
                raise RuntimeError("Coin tarama başarısız oldu.")

        with open(BACKTEST_PAIRS_FILE, "r", encoding="utf-8") as f:
            pairs = json.load(f).get("pairs", [])
        if not pairs:
            _append_log("Kriterlere uyan coin bulunamadı. Backtest iptal.\n")
            with _JOB_LOCK:
                _JOB["result"] = {"pairs": [], "summary": "Coin bulunamadı."}
            return
        _append_log(f"Bulunan çiftler: {', '.join(pairs)}\n\n")

        # 2) 1 dakikalık veriyi indir
        _append_log(f"[2/3] {len(pairs)} çift için 1m veri indiriliyor (son {days+1} gün)...\n")
        rc, out = _docker(
            ["exec", FREQTRADE_CONTAINER, "freqtrade", "download-data",
             "--exchange", "binance", "--timeframe", "1m",
             "--days", str(days + 1), "--pairs", *pairs,
             "--config", "/freqtrade/user_data/config.json"],
            timeout=1800,
        )
        _append_log(out[-2000:] + "\n")
        if rc != 0:
            raise RuntimeError("Veri indirme başarısız.")

        # 3) Backtest çalıştır
        start = (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y%m%d")
        _append_log(f"[3/3] Backtest çalışıyor (strateji={STRATEGY}, 1m, {start}-)...\n")
        rc, out = _docker(
            ["exec", FREQTRADE_CONTAINER, "freqtrade", "backtesting",
             "--strategy", STRATEGY, "--timeframe", "1m",
             "--timerange", f"{start}-", "--pairs", *pairs,
             "--config", "/freqtrade/user_data/config.json"],
            timeout=1800,
        )
        _append_log(out)
        with _JOB_LOCK:
            _JOB["result"] = {"pairs": pairs, "summary": _extract_summary(out)}
    except Exception as e:  # noqa: BLE001 - kullanıcıya gösterilecek
        _append_log(f"\nHATA: {e}\n")
    finally:
        with _JOB_LOCK:
            _JOB["running"] = False


def _run_scan_local(days, threshold, top, limit):
    """Backtest tarayıcısını webui container'ı içinde çalıştır (yedek yol)."""
    try:
        proc = subprocess.run(
            ["python", os.path.join(SCRIPTS_DIR, "scan_top_gainers.py"),
             "--days", str(days), "--threshold", str(threshold),
             "--top", str(top), "--limit", str(limit),
             "--json", BACKTEST_PAIRS_FILE],
            capture_output=True, text=True, timeout=600,
        )
        return proc.returncode, proc.stdout + proc.stderr
    except Exception as e:  # noqa: BLE001
        return 1, str(e)


def _extract_summary(output):
    """Backtest çıktısından özet tabloyu ayıkla (TOTAL satırı çevresi)."""
    lines = output.splitlines()
    keep = [ln for ln in lines if any(
        k in ln for k in ("TOTAL", "SUMMARY", "Tot Profit", "Win  Draw", "BACKTESTING REPORT")
    )]
    return "\n".join(keep[-40:]) if keep else output[-3000:]


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
