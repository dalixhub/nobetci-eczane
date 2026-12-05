# Nöbetçi Eczane Haritası

Nöbetçi eczane listelerini tek bir haritada, konumunuza en yakın olana göre sıralı gösterir.

| Şehir | Kaynak |
|---|---|
| Ankara | Ankara Eczacı Odası sitesinin iç JSON uç noktası (`aeo.org.tr/getPharmacies/TARİH`) |
| İzmir | İzmir Büyükşehir Belediyesi açık veri API'si (`openapi.izmir.bel.tr/api/ibb/nobetcieczaneler`) |
| Gaziantep (+ Kilis) | Gaziantep Eczacı Odası sayfası (tablo + harita JS dizisi, `?tarih=GG.AA.YYYY&bolge=all`) |

İzmir Eczacı Odası sitesi bot korumalı olduğu için İzmir verisi belediyenin resmi açık veri API'sinden alınıyor.

## Nasıl çalışır

```
GitHub Actions (saatlik)
  └─ scraper/all.py ─▶ ankara.py, izmir.py, gaziantep.py ─▶ site/data/<şehir>.json ─▶ commit
GitHub Pages
  └─ site/ (Leaflet + OpenStreetMap) ─▶ data/<şehir>.json okur
```

- Tüm kaynaklarda koordinat hazır geliyor, geocoding gerekmiyor. Gaziantep'te konumu girilmemiş eczanelere kaynak sabit bir nokta koyuyor; bunlar ilçe merkezine `approx: true` olarak yerleştirilir, sitede "yaklaşık" diye işaretlenir ve yol tarifi adresle aranır.
- Dünün ve bugünün listesi birlikte saklanır ([scraper/common.py](scraper/common.py)). Nöbet bitiş saatleri kaynaklarda güvenilir biçimde yer almadığı için `nobet_degisim` boş bırakılır; site İstanbul saatine göre gece yarısı bugünün listesine geçer (kaynak siteler gibi). Kullanıcı üstteki gün düğmeleriyle dünün listesine de bakabilir. Bir şehir için saat girilirse ([site/app.js](site/app.js) destekliyor) o saatten önce dünün listesi gösterilir.
- Şehir; adresteki `#izmir` ile, son seçilen şehirle ya da (seçim yoksa) kullanıcının konumuna en yakın şehirle belirlenir.
- Bir şehir hata alırsa ya da boş liste gelirse o şehrin mevcut verisine dokunulmaz, diğer şehirler yine güncellenir ve Action kırmızıya düşer.

## Yerelde çalıştırma

```sh
python3 scraper/all.py                 # tüm şehirleri günceller (sadece standart kütüphane)
python3 -m http.server -d site 8000    # http://localhost:8000
```

macOS'ta python.org kurulumu `CERTIFICATE_VERIFY_FAILED` verirse scraper'ı `SSL_CERT_FILE=/etc/ssl/cert.pem python3 scraper/all.py` ile çalıştırın.

Saat mantığını test etmek için: `http://localhost:8000/?saat=2026-12-04T03:00#izmir`

## Yayına alma

1. GitHub'da boş bir repo açın ve bu klasörü `main` dalına pushlayın.
2. Repo → **Settings → Pages → Source: GitHub Actions** seçin.
3. **Actions → Nöbetçi eczaneleri güncelle → Run workflow** ile ilk çalıştırmayı yapın. Sonrası saatlik otomatik çalışır.

## Yeni şehir eklemek

1. Önce belediyenin açık veri portalına bakın; yoksa eczacı odası sitesinin listeyi nereden yüklediğini inceleyin. Bot korumalı siteleri atlatmaya çalışmayın.
2. `scraper/<sehir>.py` yazın: kaynaktan çekip `common.pharmacy(...)` kayıtları üretsin ve `common.write_city(...)` çağırsın, bir de `run()` fonksiyonu olsun.
3. Modülü [scraper/all.py](scraper/all.py) içindeki `CITIES` listesine, şehri [site/app.js](site/app.js) içindeki `CITIES` listesine ekleyin.

Üretilen şema:

```json
{ "city": "...", "source": "...", "source_name": "...", "nobet_degisim": "", "updated_at": "...",
  "days": { "YYYY-MM-DD": [ { "name", "district", "address", "note", "phone", "lat", "lng", "approx" } ] } }
```

Koordinat vermeyen sitelerde adresler geocode edilmeli (ör. Nominatim) ve sonuçlar önbelleğe alınmalı.
