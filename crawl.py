#!/usr/bin/env python3
"""Mağazalardaki Pokémon TCG ürünlerini toplar. Yalnızca standart kütüphane."""
import html, json, re, sys, time, urllib.parse, urllib.request, urllib.robotparser
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).parent
UA = "PokeTakip/0.1 (fiyat ve stok takibi)"
MAX_PAGES = 150  # sitemap yönteminde mağaza başına ürün sayfası sınırı
KEY = re.compile(r"pok[eé]mon", re.I)
_robots = {}


def get(url):
    p = urllib.parse.urlsplit(url)
    base = f"{p.scheme}://{p.netloc}"
    if base not in _robots:
        rp = urllib.robotparser.RobotFileParser()
        try:
            rp.parse(_raw(base + "/robots.txt").splitlines())
        except urllib.error.HTTPError as e:
            if e.code != 404:
                raise
            rp.parse([])
        _robots[base] = rp
    if not _robots[base].can_fetch(UA, url):
        raise PermissionError("robots.txt izin vermiyor")
    time.sleep(1)
    return _raw(url)


def _raw(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=25) as r:
        return r.read(8_000_000).decode("utf-8", "replace")


def item(name, price, stock, url, image=None):
    try:
        price = round(float(price), 2)
    except (TypeError, ValueError):
        price = None
    return {"name": html.unescape(str(name)).strip(), "price": price or None,
            "stock": stock, "url": url,
            "image": urllib.parse.urljoin(url, image) if isinstance(image, str) and image else None}


def shopify(base):
    out = []
    for page in range(1, 21):
        rows = json.loads(get(f"{base}/products.json?limit=250&page={page}"))["products"]
        for p in rows:
            if not KEY.search(f"{p['title']} {p.get('vendor')} {p.get('product_type')} {p.get('tags')}"):
                continue
            v = p["variants"]
            avail = [x for x in v if x.get("available")]
            prices = [float(x["price"]) for x in (avail or v)]
            out.append(item(p["title"], min(prices, default=None), bool(avail),
                            f"{base}/products/{p['handle']}",
                            next((i.get("src") for i in p.get("images") or []), None)))
        if len(rows) < 250:
            break
    return out


def woocommerce(base):
    out = []
    for page in range(1, 21):
        rows = json.loads(get(f"{base}/wp-json/wc/store/v1/products?search=pokemon&per_page=100&page={page}"))
        for p in rows:
            pr = p["prices"]
            if pr.get("currency_code") != "TRY":
                continue
            price = int(pr["price"]) / 10 ** pr.get("currency_minor_unit", 2)
            out.append(item(p["name"], price, p.get("is_in_stock"), p["permalink"],
                            next((i.get("thumbnail") or i.get("src") for i in p.get("images") or []), None)))
        if len(rows) < 100:
            break
    return out


def jsonld_products(page):
    for block in re.findall(r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>', page, re.S | re.I):
        try:
            stack = [json.loads(block.strip())]
        except ValueError:
            continue
        while stack:
            n = stack.pop()
            if isinstance(n, list):
                stack.extend(n)
            elif isinstance(n, dict):
                if n.get("@type") in ("Product", ["Product"]):
                    yield n
                stack.extend(v for v in n.values() if isinstance(v, (dict, list)))


def sitemap(base):
    queue, seen, urls = [base + "/sitemap.xml"], set(), []
    while queue and len(seen) < 30:
        sm = queue.pop(0)
        seen.add(sm)
        for loc in re.findall(r"<loc>\s*(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?\s*</loc>", get(sm)):
            loc = html.unescape(loc)
            if loc.split("?")[0].endswith(".xml"):
                if loc not in seen:
                    queue.append(loc)
            elif KEY.search(loc):
                urls.append(loc)
    out = []
    for url in urls[:MAX_PAGES]:
        try:
            for p in jsonld_products(get(url)):
                offers = p.get("offers") or {}
                o = offers[0] if isinstance(offers, list) else offers
                price = o.get("price") or o.get("lowPrice")
                if o.get("priceCurrency", "TRY") != "TRY":
                    price = None
                avail = str(o.get("availability", ""))
                stock = None if not avail else ("InStock" in avail or "PreOrder" in avail)
                img = p.get("image")
                img = img[0] if isinstance(img, list) and img else img
                if isinstance(img, dict):
                    img = img.get("url")
                out.append(item(p.get("name", ""), price, stock, url, img))
                break
        except Exception as e:
            print("   atlandı:", url, e, file=sys.stderr)
    return out


def crawl_shop(shop):
    errors = []
    for method in (shopify, woocommerce, sitemap):
        try:
            found = method(shop["url"].rstrip("/"))
            if found:
                return method.__name__, found, None
            errors.append(f"{method.__name__}: ürün yok")
        except Exception as e:
            errors.append(f"{method.__name__}: {e}")
    return None, [], "; ".join(errors)


def main():
    shops = json.loads((ROOT / "shops.json").read_text("utf-8"))
    path = ROOT / "docs" / "data.json"
    old = {}
    if path.exists():
        old = {s["url"]: s for s in json.loads(path.read_text("utf-8"))["shops"]}
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    result = []
    for s in shops:
        method, products, error = crawl_shop(s)
        prev = old.get(s["url"], {})
        if error:  # eski veriyi koru, "güncel değil" diye işaretle
            products, updated = prev.get("products", []), prev.get("updated")
        else:
            updated = now
        result.append({**s, "method": method, "updated": updated, "error": error, "products": products})
        print(f"{s['name']:24} {method or 'BAŞARISIZ':12} {len(products)} ürün", error or "")
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps({"generated": now, "shops": result}, ensure_ascii=False), "utf-8")


if __name__ == "__main__":
    main()
