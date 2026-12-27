# Poké Takip kurulumu (yaklaşık 15 dakika, bilgisayardan)

1. github.com üzerinde ücretsiz hesap açın.
2. "New repository" ile `poketakip` adında **Public** bir depo oluşturun.
3. Zip'i açın. "uploading an existing file" bağlantısıyla klasörün **içindekileri** sürükleyip yükleyin.
4. `.github` klasörü gizli olduğu için yüklenmeyebilir. Depoda yoksa: "Add file" > "Create new file",
   ad olarak `.github/workflows/guncelle.yml` yazın, dosyanın içeriğini yapıştırıp kaydedin.
5. Settings > Actions > General > Workflow permissions: "Read and write permissions" seçin.
6. Settings > Pages: Source "Deploy from a branch", Branch `main`, klasör `/docs`.
7. Actions > Guncelle > "Run workflow". Bitince siteniz `https://KULLANICIADI.github.io/poketakip/` adresinde olur.

## Yeni mağaza keşfi (isteğe bağlı)
Brave Search API anahtarı alın (ücret koşullarını kayıt sırasında kontrol edin), sonra
Settings > Secrets and variables > Actions altında `BRAVE_API_KEY` adıyla ekleyin.
Bulunan adaylar `adaylar.md` dosyasına yazılır. Uygun olanı `shops.json` dosyasına ekleyin.

## Bilmeniz gerekenler
- İlk çalıştırmanın günlüğünde her mağazanın kaç ürün verdiği yazar. "BAŞARISIZ" olanlar için özel kod gerekir.
- Sitemap yöntemiyle taranan mağazalarda adresinde "pokemon" geçen en çok 150 ürün alınır.
- Zamanlanmış görevler gecikebilir. Depoda uzun süre hareket olmazsa GitHub zamanlamayı durdurabilir.
- Site herkese açıktır. Ticari kullanım öncesinde mağazaların kullanım şartlarını kontrol edin.
