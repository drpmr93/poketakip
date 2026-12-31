import json, unittest, urllib.error
from unittest import mock
import crawl
from classify import enrich

def ld(name, price, avail="InStock", **k):
    return ('<title>%s | X</title><script type="application/ld+json">%s</script>' % (name, json.dumps(
        {"@graph": [{"@type": "ItemList", "x": [{"@type": "Product", "name": "Yan ürün", "offers": {"price": 1}}]},
                    {"@type": "Product", "name": name, "offers": {"price": price, "priceCurrency": "TRY",
                     "availability": "https://schema.org/" + avail}, **k}]})))

SITE = {
 "https://a.test/robots.txt": "User-agent: *\nDisallow: /gizli",
 "https://a.test/k?p=1": '<a href="/menu">m</a><a href="/u1">x</a><a href="/u2?r=1">x</a>',
 "https://a.test/k?p=2": '<a href="/menu">m</a><a href="/u3">x</a><a href="/gizli">x</a>',
 "https://a.test/k?p=3": '<a href="/menu">m</a><a href="/u4">x</a>',
 "https://a.test/k?p=4": '<a href="/menu">m</a><a href="/u4">x</a>',
 "https://a.test/u1": ld("Pokémon Delta Reign Booster Box", "1.234,50"),
 "https://a.test/u2": ld("Pokemon 151 Booster Bundle", 99.9, "OutOfStock"),
 "https://a.test/u3": ld("One Piece OP-01 Booster Box", 5),
 "https://a.test/u4": ld("Pokemon Delta Reign ETB", "2500.00", "PreOrder", image=["/r.jpg"]),
}

def fake(url):
    if "b.test" in url:
        raise urllib.error.HTTPError(url, 403, "x", {}, None)
    if url not in SITE:
        raise urllib.error.HTTPError(url, 404, "x", {}, None)
    return SITE[url]

@mock.patch("crawl.time.sleep", lambda s: None)
@mock.patch("crawl._raw", fake)
class T(unittest.TestCase):
    SHOP = {"name": "A", "url": "https://a.test", "seeds": ["https://a.test/k?p={page}"]}
    def test_listing(self):
        m, ps, st, _ = crawl.crawl_shop(self.SHOP)
        d = {p["url"][-2:]: p for p in ps}
        self.assertEqual(sorted(d), ["u1", "u2", "u4"])
        self.assertEqual((d["u1"]["price"], d["u1"]["stock"]), (1234.5, True))
        self.assertIs(d["u2"]["stock"], False)
        self.assertTrue(d["u4"]["preorder"]); self.assertEqual(d["u4"]["image"], "https://a.test/r.jpg")
    def test_category_page(self):
        page = ld("Pokemon A", 50).replace("<title>Pokemon A | X", "<title>Booster Box | X")
        page += ld("Pokemon B", 60).split("</title>")[1]
        self.assertIsNone(crawl.parse_product(page, "https://a.test/k")[0])
    def test_blocked(self):
        self.assertEqual(crawl.crawl_shop({"name": "B", "url": "https://b.test"})[2], "blocked")
    def test_price_change(self):
        res = crawl.crawl_shop(self.SHOP)
        prev = {"complete": True, "products": [{"url": "https://a.test/u1", "price": 2000}], "updated": crawl.now()}
        u = {p["url"][-2:]: p for p in crawl.merge(self.SHOP, prev, res, crawl.now())["products"]}
        self.assertEqual(u["u1"]["was"], 2000); self.assertTrue(u["u2"]["first"])
    def test_small_drift_and_moved_domain(self):
        res = crawl.crawl_shop(self.SHOP)
        prev = {"complete": True, "products": [{"url": "https://eski.test/u1", "price": 1234}], "updated": crawl.now()}
        u = {p["url"][-2:]: p for p in crawl.merge(self.SHOP, prev, res, crawl.now())["products"]}
        self.assertNotIn("was", u["u1"]); self.assertIsNone(u["u1"].get("first"))
    def test_foreign_domain(self):
        with mock.patch("crawl.from_sitemap", lambda c, p: ["https://baska.test/u1"]):
            r = crawl.crawl_shop({"name": "A", "url": "https://a.test", "sitemap": "."})
        self.assertEqual((r[1], r[2]), ([], "error")); self.assertIn("baska.test", r[3])
    def test_html_shop(self):
        page = '<h1 class="a"> Pokemon TCG: ex Tin </h1><div><!--[if]--><span class="b"> ₺3.900,00 </span><span class="text-xl line-through"> ₺6.900,00 </span></div><span>%s</span><form>₺1</form>'
        got = [crawl.parse_html(page % x, "https://a.test/u")[0] for x in ("Stokta", "Stokta Yok", "Tükendi", "")]
        self.assertEqual([(g["name"], g["price"], g["stock"]) for g in got], [("Pokemon TCG: ex Tin", 3900.0, x) for x in (True, False, False, None)])
        old_first = page.replace('<span class="b"> ₺3.900,00 </span><span class="text-xl line-through"> ₺6.900,00 </span>', '<span class="line-through">₺6.900,00</span><span>₺3.900,00</span>')
        self.assertEqual(crawl.parse_html(old_first % "Stokta", "https://a.test/u")[0]["price"], 3900.0)

class C(unittest.TestCase):
    def check(self, name, typ, grp):
        p = enrich({"name": name}); self.assertEqual((p["type"], p["group"]), (typ, grp), name)
    def test_new_shops(self):
        self.check("30th Anniversary Booster Pack", "Booster Pack", "30th Celebration Booster Pack · İngilizce")
        self.check("30th Anniversary Japanese Booster Pack", "Booster Pack", "30th Celebration Booster Pack · Japonca")
        self.check("Pokemon TCG Çince 30. Yıl Kutlaması Tek Booster Paketi", "Booster Pack", "30th Celebration Booster Pack · Çince")
        self.check("30th Anniversary Single Packs", "Booster Pack", "30th Celebration Booster Pack · İngilizce")
        self.check("30th Celebration Classic Collection Booster Pack", "Booster Pack", None)
        self.check("30th Anniversary 2Pack Blister", "Blister", None)
        self.check("Chaos Rising Elite Trainer Box (İTALYANCA)", "Elite Trainer Box", "Chaos Rising Elite Trainer Box · İtalyanca")
        self.check("Mega Evolution Collector Pin 3-Pack : Charizard Y", "Booster Pack", None)
        self.check("Pokémon Go ETB Sleeves", "Aksesuar", None)
        self.check("Chinese Gem Pack Vol5 Booster Box - 18Pack", "Booster Box", "Gem Pack Vol. 5 Booster Box · Çince")
        self.check("30th Anniversary Celebrations Elite Trainer Box", "Elite Trainer Box", "30th Celebration Elite Trainer Box · İngilizce")
        self.check("Pikachu V - SWSH285", "Tekli kart", None)
    def test_names(self):
        E, J = " · İngilizce", " · Japonca"
        self.check("Pokémon TCG: Mega Evolution Chaos Rising Booster Box", "Booster Box", "Chaos Rising Booster Box" + E)
        self.check("Pokemon TCG: Delta Reign Booster Box (36 Paket)", "Booster Box", "Delta Reign Booster Box" + E)
        self.check("Inferno X Booster Box (Japanese)", "Booster Box", "Inferno X Booster Box" + J)
        self.check("Pokémon TCG: Pitch Black HALF Booster Box", "Booster Box", None)
        self.check("White Flare Pokemon Center Elite Trainer Box (Exclusive)", "Elite Trainer Box", "White Flare Elite Trainer Box (Pokémon Center)" + E)
        self.check("Pokemon TCG Black Bolt & White Flare Mini Tin (Rastgele)", "Tin", None)
        self.check("Gem Pack Vol.2 Booster Pack (Chinese)", "Booster Pack", "Gem Pack Vol. 2 Booster Pack · Çince")
        self.check("Mewtwo ex 128/103 - Special Art Rare (Japanese)", "Tekli kart", None)
        self.check("Charizard #4 - Base Set 2 - PSA 6", "Graded", None)
        self.check("Vivid Voltage JP Booster Box Acrylic Case", "Aksesuar", None)
    def test_number(self):
        self.assertEqual([crawl.number(x) for x in ("1.999,90 TL", "1,999.90", "11990.9", 5, "", 0.99)], [1999.9, 1999.9, 11990.9, 5, None, None])

if __name__ == "__main__":
    unittest.main()
