# Kartkaça (eski adı Poké Takip)

- `shops.json`: takip edilen mağazalar. `seeds` ürün listesi sayfaları, `sitemap` ürün adresi filtresi, `delay` istekler arası bekleme (sn).
- `crawl.py`: yaklaşık 4 saatte bir GitHub Actions ile çalışır, sonucu `docs/data.json` dosyasına yazar.
- `classify.py`: ürün türü, dili ve mağazalar arası eşleştirme. Yeni set çıkınca adı `SETS` listesine eklenir.
- `discover.py`: `BRAVE_API_KEY` tanımlıysa günde bir yeni mağaza arar, adayları `adaylar.md` dosyasına yazar.
- `docs/index.html`: site.

Okunamayan mağazalar zorlanmaz ve sitede gösterilmez; her taramada yeniden denenir, okunabilince kendiliğinden geri gelir.

## Otomatik denetim (açık)
`denetim/denetle.py` canlı siteyi kontrol eder: site açılıyor mu, veriler güncel mi, mağaza kayboldu mu, ürün sayısı ani düştü mü, bağlantılar çalışıyor mu.
Sorun bulursa depoda bir "issue" açar, düzelince kapatır. Her taramadan sonra ve günde üç kez çalışır; kapatmak için `.github/workflows/denetim.yml` içindeki `schedule` ve `workflow_run` bölümlerini silin. `denetim/bildirim.py` son dönemdeki değişiklikleri özetler, telefon bildirimleri buradan hazırlanır. Alan adı değişince `denetim/ayar.json` içindeki `site` adresini güncelleyin.

## Halka açılırken
`docs/index.html` içindeki `noindex` satırını kaldırın; aksi halde site arama motorlarında listelenmez.

## Alan adı
Site https://kartkaca.com adresinde (METUnic, yenileme 1 Ocak 2028). DNS: dört A kaydı (185.199.108-111.153) ve www için CNAME drpmr93.github.io. Adres `docs/CNAME` dosyasında; bu dosya silinirse alan adı siteden kopar. kartkaca.com.tr METUnic'te kartkaca.com'a yönlendirilir.

## Görseller
Sitede mağaza, stok veya marka fotoğrafı kullanılmaz; `docs/index.html` içindeki `art()` her ürün türü için özgün çizim üretir ve tarayıcı görsel adresi kaydetmez.
