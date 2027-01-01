#!/usr/bin/env python3
"""Mağazalardaki kapalı Magic ürünlerini toplar ve docs/mtg.json dosyasına yazar.

Sayfa okuma, robots.txt ve hız kuralları crawl.py'den gelir; burada yalnızca neyin aranacağı değişir.
Pokémon taramasından ayrı çalışır, birindeki sorun diğerini etkilemez."""
import html
import json
import re
import sys
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import crawl
import siniflandir as s

OUT = HERE.parent / "docs" / "mtg.json"
URLS = r"magic-*the-*gathering|(^|[/-])mtg([/-]|$)|/magic-|commander-deck|(play|collector|jumpstart)-booster"
SHOPS = {}
sitemap_urls = crawl.from_sitemap


def next_links(c, seeds, link):
    """Sayfa numarası yerine "sonraki" bağlantısı kullanan mağazalar."""
    urls, page, seen = {}, seeds[0], set()
    while page and page not in seen and len(seen) < 40 and not c.late():
        seen.add(page)
        text = c.get(page)
        for href in re.findall(r"""<a\b[^>]*?href=["']([^"'#?]+)""", text, re.I):
            u = urllib.parse.urljoin(page, html.unescape(href))
            if u.startswith(c.base + "/") and re.search(link or ".", u):
                urls[u] = 1
        m = re.search(r"""href=["']([^"']*direction=next[^"']*)""", text)
        page = m and urllib.parse.urljoin(page, html.unescape(m[1]))
        if page and not page.startswith(c.base + "/"):
            break
    return list(urls)


def product_urls(c, _):
    shop, urls, error = SHOPS[c.base], [], None
    if not shop.get("no_sitemap"):
        try:
            urls = sitemap_urls(c, shop.get("sitemap", URLS))
        except Exception as e:
            error = e
    if shop.get("categories"):
        for cat in shop["categories"]:  # ayrı ayrı: iki kategoride birden bulunan ürün menü bağlantısı sanılmasın
            urls += (next_links if shop.get("next_links") else crawl.from_listing)(c, [cat], shop.get("link"))
    elif error:
        raise error
    return [u for u in dict.fromkeys(urls) if "/account" not in u]


def woocommerce(c):
    out = {}
    for word in ("magic", "mtg"):
        for page in range(1, 21):
            rows = json.loads(c.get(f"{c.base}/wp-json/wc/store/v1/products?search={word}&per_page=100&page={page}"))
            for p in rows:
                text = html.unescape(" ".join([p["name"]] + [x.get("name", "") for x in p.get("categories") or []]))
                pr = p["prices"]
                if pr.get("currency_code") == "TRY" and s.SURE.search(text):
                    out[p["permalink"]] = crawl.item(p["name"], int(pr["price"]) / 10 ** pr.get("currency_minor_unit", 2), p.get("is_in_stock"),
                                                     p["permalink"], next((i.get("thumbnail") or i.get("src") for i in p.get("images") or []), None))
            if len(rows) < 100:
                break
    return list(out.values())


def setup():
    crawl.KEY, crawl.OTHER, crawl.known_set, crawl.enrich = s.SURE, s.NotSealed, s.known, s.enrich
    crawl.woocommerce, crawl.from_sitemap, crawl.BUDGET = woocommerce, product_urls, 25 * 60


def main():
    setup()
    shops = json.loads((HERE / "magazalar.json").read_text("utf-8"))
    only = set(sys.argv[1:])  # mağaza adı verilirse yalnızca onlar taranır, ötekilerin verisi korunur
    for shop in shops:
        shop["only_pokemon"] = shop.get("only_magic", False)  # crawl.py'deki "tümü bu oyundan" işareti
        if shop.get("categories") or shop.get("sitemap"):
            shop.setdefault("sitemap", URLS)
        SHOPS[shop["url"].rstrip("/")] = shop
    old = {x["url"]: x for x in json.loads(OUT.read_text("utf-8"))["shops"]} if OUT.exists() else {}
    order = [x["url"] for x in shops]
    shops = [x for x in shops if not only or x["name"] in only]
    stamp, infos = crawl.now(), [{} for _ in shops]
    with ThreadPoolExecutor(len(shops)) as ex:
        results = list(ex.map(lambda x, i: crawl.crawl_shop(x, old.get(x["url"], {}).get("products", []),
                                                            old.get(x["url"], {}).get("skip"), i), shops, infos))
    data = [crawl.merge(x, old.get(x["url"], {}), r, stamp, i) for x, r, i in zip(shops, results, infos)]
    for x in data:
        p = x["products"]
        print(f"{x['name']:20}{x['status']:9}{x['method'] or '-':12}{len(p):4} ürün {sum(q['stock'] is True for q in p):4} stokta "
              f"{sum(q['price'] is None for q in p):3} fiyatsız {x.get('candidates', '')} {x['detail'] or ''}")
    if not any(x["status"] == "ok" for x in data):
        sys.exit("Hiçbir mağaza okunamadı")
    if only:
        new = {**old, **{x["url"]: x for x in data}}
        data = [new[u] for u in order if u in new]
    OUT.write_text(json.dumps({"generated": crawl.now(), "shops": data}, ensure_ascii=False, separators=(",", ":")), "utf-8")


if __name__ == "__main__":
    main()
