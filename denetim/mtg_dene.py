#!/usr/bin/env python3
"""İzlenen mağazalardaki Magic: The Gathering ürünlerini sayar ve günlüğe yazar; siteyi ve veriyi değiştirmez."""
import html, json, re, sys, urllib.parse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))
import crawl
crawl.BUDGET = 15 * 60
MAX = 120  # mağaza başına açılacak en çok ürün sayfası
SURE = re.compile(r"magic[\s:\-–]*(the)?[\s\-]*gathering|\bmtg\b", re.I)
URL = re.compile(r"magic-?the|the-gathering|(^|[/-])mtg([/-]|$)|commander-deck|(play|collector|draft|set)-booster|/magic([/-]|$)", re.I)
POKE = re.compile(r"pok[eé]mon|yu-?gi-?oh|one piece|lorcana|riftbound|digimon", re.I)
KINDS = [("Aksesuar", r"sleeve|playmat|deck ?box|binder|toploader|alb[uü]m|kılıf|ultra pro|gamegenic|dragon shield"),
         ("Commander Deck", r"commander"), ("Collector Booster", r"collector"), ("Play Booster", r"play booster"),
         ("Draft/Set Booster", r"(draft|set|jumpstart) ?booster|jumpstart"), ("Bundle", r"bundle|fat pack"),
         ("Prerelease", r"pre-?release"), ("Başlangıç/Deste", r"starter|beginner|deck|deste"),
         ("Diğer booster", r"booster|paket|pack"), ("Kutu/Set", r"box|kutu|secret lair|\bset\b|collection")]


def kind(n):
    return next((k for k, rx in KINDS if re.search(rx, n, re.I)), "Tekli/diğer")


def shopify(c):
    out = []
    for page in range(1, 41):
        rows = json.loads(c.get(f"{c.base}/products.json?limit=250&page={page}"))["products"]
        for p in rows:
            if SURE.search(f"{p['title']} {p.get('vendor')} {p.get('product_type')} {p.get('tags')}") and not POKE.search(p["title"]):
                av = [v for v in p["variants"] if v.get("available")]
                out.append(crawl.item(p["title"], min((float(v["price"]) for v in av or p["variants"]), default=None),
                                      bool(av), f"{c.base}/products/{p['handle']}"))
        if len(rows) < 250 or c.late():
            break
    return out


def woo(c):
    out = {}
    for q in ("magic", "mtg"):
        for page in range(1, 11):
            rows = json.loads(c.get(f"{c.base}/wp-json/wc/store/v1/products?search={q}&per_page=100&page={page}"))
            for p in rows:
                cats = " ".join(x.get("name", "") for x in p.get("categories") or [])
                if SURE.search(html.unescape(f"{p['name']} {cats}")) and not POKE.search(p["name"]):
                    pr = p["prices"]
                    out[p["permalink"]] = crawl.item(p["name"], int(pr["price"]) / 10 ** pr.get("currency_minor_unit", 2),
                                                     p.get("is_in_stock"), p["permalink"])
            if len(rows) < 100 or c.late():
                break
    return list(out.values())


def pages(c, shop, notes):
    urls = []
    try:
        urls = crawl.from_sitemap(c, URL.pattern)
        notes.append(f"site haritasında {len(urls)} aday")
    except Exception as e:
        notes.append(f"site haritası: {repr(e)[:80]}")
    try:  # ana sayfadaki Magic kategorileri
        cats = []
        for m in re.finditer(r"""<a\b[^>]*?href=["']([^"'#]+)["'][^>]*>(.*?)</a>""", c.get(c.base + "/"), re.S | re.I):
            u = urllib.parse.urljoin(c.base + "/", html.unescape(m[1]))
            if (SURE.search(re.sub(r"<[^>]+>", " ", m[2])) or URL.search(u)) and urllib.parse.urlsplit(u).netloc == urllib.parse.urlsplit(c.base).netloc:
                cats.append(u)
        cats = list(dict.fromkeys(cats))[:6]
        notes.append("menüde: " + (", ".join(cats) or "yok"))
        if cats:
            urls += cats + crawl.from_listing(c, cats, shop.get("link"))
    except Exception as e:
        notes.append(f"ana sayfa: {repr(e)[:80]}")
    host = lambda u: urllib.parse.urlsplit(u).netloc.removeprefix("www.")
    urls = [u for u in dict.fromkeys(urls) if host(u) == host(c.base)]
    urls.sort(key=lambda u: not URL.search(u))
    out, fails = {}, 0
    for u in urls[:MAX]:
        if c.late() or fails >= 8:
            break
        try:
            p, text = (crawl.parse_html if shop.get("html") else crawl.parse_product)(c.get(u), u)
            fails = 0
        except Exception:
            fails += 1
            continue
        if p and (SURE.search(text) or URL.search(u)) and not POKE.search(p["name"]):
            out[u] = p
    notes.append(f"{min(len(urls), MAX)}/{len(urls)} sayfa denendi, {fails} ardışık hata")
    return list(out.values())


def probe(shop):
    notes = []
    try:
        c = crawl.Client(shop)
    except Exception as e:
        return shop, [], [f"açılamadı: {repr(e)[:100]}"]
    for name, f in (("shopify", shopify), ("woo", woo)):
        try:
            r = f(c)
            notes.append(f"{name}: {len(r)}")
            return shop, r, notes  # altyapı yanıt verdi, sonuç kesin
        except Exception:
            pass
    return shop, pages(c, shop, notes), notes


if __name__ == "__main__":
    shops = json.loads((Path(__file__).parent.parent / "shops.json").read_text("utf-8"))
    total = []
    with ThreadPoolExecutor(len(shops)) as ex:
        for shop, prods, notes in ex.map(probe, shops):
            kinds = {}
            for p in prods:
                kinds.setdefault(kind(p["name"]), []).append(p)
            total += [(shop["name"], p) for p in prods]
            print(f"## {shop['name']}: {len(prods)} ürün, {sum(p['stock'] is True for p in prods)} stokta | {'; '.join(notes)}")
            for k, v in sorted(kinds.items()):
                print(f"   {k}: {len(v)} ({sum(p['stock'] is True for p in v)} stokta) örnek: "
                      + " | ".join(f"{p['name'][:70]} = {p['price']}" for p in sorted(v, key=lambda p: p["stock"] is not True)[:5]))
    print(f"TOPLAM {len(total)} ürün, {sum(p['stock'] is True for _, p in total)} stokta, {len({s for s, _ in total})} mağaza")
    print("JSON " + json.dumps([[s, kind(p["name"]), p["name"], p["price"], p["stock"], p["url"]] for s, p in total], ensure_ascii=False))
