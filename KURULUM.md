# Poké Takip

- `shops.json`: takip edilen mağazalar. `seeds` ürün listesi sayfaları, `sitemap` ürün adresi filtresi, `delay` istekler arası bekleme (sn).
- `crawl.py`: yaklaşık 4 saatte bir GitHub Actions ile çalışır, sonucu `docs/data.json` dosyasına yazar.
- `classify.py`: ürün türü, dili ve mağazalar arası eşleştirme. Yeni set çıkınca adı `SETS` listesine eklenir.
- `discover.py`: `BRAVE_API_KEY` tanımlıysa günde bir yeni mağaza arar, adayları `adaylar.md` dosyasına yazar.
- `docs/index.html`: site.

Okunamayan mağazalar zorlanmaz ve sitede gösterilmez; her taramada yeniden denenir, okunabilince kendiliğinden geri gelir.
