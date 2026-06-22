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
| `user_data/config.example.json` | Freqtrade yapılandırma şablonu (Binance, dry-run) |
| `user_data/strategies/SampleStrategy.py` | Örnek RSI + EMA stratejisi |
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

Web arayüzü (FreqUI): tarayıcıdan **http://127.0.0.1:8080**
(kullanıcı adı/şifre `.env` ve `config.json` içinde tanımlı).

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
