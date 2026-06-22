#!/usr/bin/env bash
# Freqtrade + Binance kurulum yardımcısı
# Kullanım: ./setup.sh
set -euo pipefail

cd "$(dirname "$0")"

echo "==> Freqtrade kurulum başlatılıyor..."

# 1) .env dosyası
if [[ ! -f .env ]]; then
    cp .env.example .env
    echo "  [+] .env oluşturuldu. API anahtarlarınızı doldurun (sadece gerçek işlem için)."
else
    echo "  [=] .env zaten mevcut, atlanıyor."
fi

# 2) config.json
if [[ ! -f user_data/config.json ]]; then
    cp user_data/config.example.json user_data/config.json
    echo "  [+] user_data/config.json oluşturuldu (dry_run=true / simülasyon)."
else
    echo "  [=] user_data/config.json zaten mevcut, atlanıyor."
fi

# 3) Gerekli klasörler
mkdir -p user_data/logs user_data/data
echo "  [+] user_data/logs ve user_data/data klasörleri hazır."

# 4) jwt_secret_key / ws_token için rastgele değer öner
if command -v openssl >/dev/null 2>&1; then
    echo ""
    echo "==> config.json içindeki jwt_secret_key için önerilen değer:"
    openssl rand -hex 32
    echo "==> ws_token için önerilen değer:"
    openssl rand -hex 16
fi

echo ""
echo "==> Hazır! Sonraki adımlar:"
echo "  1) user_data/config.json dosyasını düzenleyin (işlem çiftleri, miktar vb.)"
echo "  2) Simülasyonu başlatın:  docker compose up -d"
echo "  3) Logları izleyin:        docker compose logs -f"
echo "  4) FreqUI arayüzü:         http://127.0.0.1:8080"
echo ""
echo "  GERÇEK PARAYA GEÇMEDEN ÖNCE: config.json içinde dry_run=false yapın ve"
echo "  .env içine Binance API anahtarlarınızı girin. Önce mutlaka backtest yapın!"
