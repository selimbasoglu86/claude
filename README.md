# Freqtrade + Binance Alım-Satım Altyapısı

Bu depo, [Freqtrade](https://www.freqtrade.io/) kullanarak Binance üzerinde
otomatik alım-satım yapmak için hazırlanmış bir başlangıç altyapısıdır.
Docker tabanlıdır, varsayılan olarak **simülasyon (dry-run)** modunda gelir.

> ⚠️ **Risk uyarısı:** Kripto para alım-satımı yüksek risklidir ve tüm
> sermayenizi kaybedebilirsiniz. Bu repo bir yatırım tavsiyesi değildir.
> Gerçek parayla çalışmadan önce mutlaka backtest yapın ve küçük miktarlarla
> test edin. Sorumluluk tamamen size aittir.

---

## İçindekiler

| Dosya / Klasör | Açıklama |
|---|---|
| `docker-compose.yml` | Freqtrade'i Docker ile çalıştırma tanımı |
| `.env.example` | API anahtarları ve gizli bilgiler şablonu |
| `user_data/config.example.json` | Freqtrade yapılandırma şablonu (Binance, dry-run, 1m) |
| `user_data/strategies/SampleStrategy.py` | RSI + EMA stratejisi (parametreleri JSON'dan okur) |
| `user_data/strategy_params.json` | Arayüzden düzenlenebilen strateji parametreleri |
| `webui/` | Sade + grafikli özel panel (Flask + Chart.js) |
| `scripts/scan_top_gainers.py` | Binance'te N günde %X+ artan coin tarayıcısı |
| `setup.sh` | Tek komutla ilk kurulum yardımcısı |

---

## Gereksinimler

- [Docker](https://docs.docker.com/get-docker/) ve Docker Compose
- (Gerçek işlem için) Binance hesabı + API anahtarı

---

## Hızlı Başlangıç

```bash
# 1) Kurulum yardımcısını çalıştır (config.json ve .env'i hazırlar)
chmod +x setup.sh
./setup.sh

# 2) İmajı indir
docker compose pull

# 3) Simülasyonu başlat (dry-run — gerçek para harcanmaz)
docker compose up -d

# 4) Logları izle
docker compose logs -f
```

Arayüzler:
- **Özel Panel (bu repo):** <http://127.0.0.1:5000> — işlem takibi, parametre düzenleme, backtest
- **FreqUI (resmi):** <http://127.0.0.1:8080> — gelişmiş kontrol (kullanıcı adı/şifre `.env`'de)

---

## Özel Panel (Web Arayüzü)

`docker compose up -d` ile birlikte `webui` servisi de başlar. <http://127.0.0.1:5000>
adresinden üç sayfaya erişirsiniz:

1. **Panel** — Açık/kapalı işlemler, toplam kâr/zarar, kazanma oranı ve kümülatif
   K/Z grafiği. 10 saniyede bir otomatik yenilenir.
2. **Strateji Ayarları** — RSI/EMA periyotları, alış/satış eşikleri, stoploss, ROI,
   trailing stop gibi parametreleri formdan düzenleyin → **Kaydet** → **Botu Yeniden
   Başlat**. Değişiklikler `user_data/strategy_params.json`'a yazılır ve strateji
   yeniden başlatınca bunları okur.
3. **Backtest** — Binance'te **son N günde %X+ artan** coinleri bulur, **1 dakikalık**
   verilerini indirir ve mevcut strateji ile backtest çalıştırır. Sonuç ekranda
   gösterilir. (Varsayılan: son 5 gün, %50+.)

> Panel, botu yeniden başlatmak ve backtest çalıştırmak için Docker soketini
> (`/var/run/docker.sock`) kullanır. Bu yüzden sadece `127.0.0.1` üzerinden yayınlanır;
> dışarı açmayın.

### Backtest mantığı (özetle)
`Backtest` sayfasındaki **Başlat** düğmesi şunları sırayla yapar:
1. `scripts/scan_top_gainers.py` ile Binance'ten kriterlere uyan çiftleri bulur
   (`user_data/backtest_pairs.json`'a yazar).
2. Bu çiftler için 1m geçmiş veriyi indirir (`freqtrade download-data`).
3. Mevcut strateji ile backtest çalıştırır (`freqtrade backtesting --timeframe 1m`).

Aynı taramayı komut satırından da yapabilirsiniz:
```bash
docker compose exec freqtrade python /freqtrade/scripts/scan_top_gainers.py \
  --days 5 --threshold 50 --top 200 --limit 30
```

---

## Yapılandırma

### 1. config.json
`user_data/config.example.json` dosyasını `user_data/config.json` olarak
kopyalayın (setup.sh bunu otomatik yapar) ve şu alanları kendinize göre düzenleyin:

- `stake_currency` / `stake_amount` — işlem başına kullanılacak para birimi ve miktar
- `max_open_trades` — aynı anda açık olabilecek işlem sayısı
- `pair_whitelist` — işlem yapılacak çiftler (örn. `BTC/USDT`)
- `dry_run` — `true` = simülasyon, `false` = gerçek işlem
- `api_server.jwt_secret_key` ve `ws_token` — rastgele uzun değerlerle değiştirin

### 2. API anahtarları (.env)
`.env.example` dosyasını `.env` olarak kopyalayın ve Binance anahtarlarınızı girin.
Anahtarları **Binance > Account > API Management** üzerinden oluşturun:

- ✅ "Enable Spot & Margin Trading" yetkisini açın
- ❌ "Enable Withdrawals" (Para Çekme) yetkisini **kapalı bırakın**
- 🔒 Mümkünse IP kısıtlaması (whitelist) ekleyin

> `.env` ve `user_data/config.json` `.gitignore` içindedir — **asla commit etmeyin.**

---

## Backtest (geçmiş veriyle test)

Gerçek paraya geçmeden önce stratejinizi geçmiş veriyle test edin:

```bash
# Geçmiş veriyi indir (son 30 gün, 5 dakikalık mumlar)
docker compose run --rm freqtrade download-data \
  --exchange binance --timeframes 5m --days 30

# Backtest çalıştır
docker compose run --rm freqtrade backtesting \
  --strategy SampleStrategy --timeframe 5m --timerange=20250101-
```

---

## Strateji geliştirme

Örnek strateji: `user_data/strategies/SampleStrategy.py` (RSI + EMA tabanlı).
Kendi stratejinizi yazmak için bu dosyayı kopyalayıp düzenleyin, sonra
`docker-compose.yml` içindeki `--strategy SampleStrategy` kısmını yeni
strateji adınızla değiştirin.

Dokümantasyon: <https://www.freqtrade.io/en/stable/strategy-customization/>

---

## Sık kullanılan komutlar

```bash
docker compose up -d          # Botu başlat
docker compose down           # Botu durdur
docker compose logs -f        # Canlı log
docker compose restart        # Yeniden başlat
docker compose pull           # Yeni sürüme güncelle
```

---

## Gerçek İşleme Geçiş Kontrol Listesi

1. [ ] Stratejiyi backtest ettim, sonuçlar makul.
2. [ ] `config.json` içinde `dry_run` değerini `false` yaptım.
3. [ ] `.env` içine Binance API anahtarlarımı girdim (para çekme yetkisi KAPALI).
4. [ ] `stake_amount` ve `max_open_trades` değerlerini düşük tuttum.
5. [ ] `jwt_secret_key`, `ws_token` ve API şifresini güçlü değerlerle değiştirdim.
6. [ ] Küçük miktarla canlı testi yaptım.
