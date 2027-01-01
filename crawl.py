#!/usr/bin/env python3
"""Mağazalardaki Pokémon TCG ürünlerini toplar. Yalnızca standart kütüphane kullanır.

robots.txt kurallarına uyar, kendini açıkça tanıtır ve erişimi reddeden mağazayı zorlamaz.
"""
import html
import json
import re
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import urllib.robotparser
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

from classify import OTHER, enrich, known_set

ROOT = Path(__file__).parent
UA = "Kartkaca/0.3 (+https://github.com/drpmr93/poketakip)"
BUDGET = 40 * 60     # mağaza başına en uzun süre (sn)
KEEP_DAYS = 3        # bu süre doğrulanamayan ürün listeden düşer
KEY = re.compile(r"pok[eé]mon", re.I)


class Blocked(Exception):
    """Mağaza otomatik erişimi reddediyor."""


def _raw(url):
    parts = urllib.parse.urlsplit(url)
    url = urllib.parse.urlunsplit(parts._replace(path=urllib.parse.quote(parts.path, safe="/%:@!$&'()*+,;=~-._"),
                                                 query=urllib.parse.quote(parts.query, safe="=&%+/:,;-._~")))
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "tr"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read(12_000_000).decode("utf-8", "replace")


class Client:
    def __init__(self, shop):
        self.base = shop["url"].rstrip("/")
        self.delay = shop.get("delay", 1)
        self.end = time.monotonic() + BUDGET
        self.robots = urllib.robotparser.RobotFileParser()
        try:
            self.robots.parse(_raw(self.base + "/robots.txt").splitlines())
        except urllib.error.HTTPError as e:
            if e.code in (401, 403):
                raise Blocked(f"HTTP {e.code}")
            if e.code not in (404, 410):
                raise
            self.robots.parse([])
        self.delay = max(self.delay, min(float(self.robots.crawl_delay(UA) or 0), 30))

    def late(self):
        return time.monotonic() > self.end

    def get(self, url):
        if not self.robots.can_fetch(UA, url):
            raise PermissionError("robots.txt izin vermiyor")
        for attempt in range(3):
            time.sleep(self.delay)
            try:
                return _raw(url)
            except urllib.error.HTTPError as e:
                if e.code not in (429, 503) or attempt == 2:
                    raise
                wait = e.headers.get("Retry-After", "") if e.headers else ""
                self.delay = min(self.delay * 2, 15)
                time.sleep(min(int(wait) if wait.isdigit() else 60, 300))


def number(v):
    if isinstance(v, (int, float)):
        return round(float(v), 2) if v >= 5 else None
    s = re.sub(r"[^\d.,]", "", str(v or ""))
    if "," in s and s.rfind(",") > s.rfind("."):
        s = s.replace(".", "").replace(",", ".")
    else:
        s = s.replace(",", "")
        if s.count(".") > 1:
            s = s.replace(".", "")
    try:
        n = round(float(s), 2)
        return n if n >= 5 else None  # 0 ve 0,99 gibi yer tutucu fiyatlar
    except ValueError:
        return None


def item(name, price, stock, url, image=None, preorder=False):
    # image bilerek kaydedilmez: sitede mağaza fotoğrafı yerine özgün çizimler kullanılır
    return {"name": re.sub(r"\s+", " ", html.unescape(html.unescape(str(name)))).strip(), "price": number(price),
            "stock": stock, "preorder": preorder, "url": url}


# ---------- hazır ürün listesi sunan altyapılar ----------
def shopify(c):
    out = []
    for page in range(1, 41):
        rows = json.loads(c.get(f"{c.base}/products.json?limit=250&page={page}"))["products"]
        for p in rows:
            if not KEY.search(f"{p['title']} {p.get('vendor')} {p.get('product_type')} {p.get('tags')}"):
                continue
            avail = [x for x in p["variants"] if x.get("available")]
            prices = [float(x["price"]) for x in (avail or p["variants"])]
            out.append(item(p["title"], min(prices, default=None), bool(avail), f"{c.base}/products/{p['handle']}",
                            next((i.get("src") for i in p.get("images") or []), None)))
        if len(rows) < 250:
            break
    return out


def woocommerce(c):
    out = []
    for page in range(1, 41):
        rows = json.loads(c.get(f"{c.base}/wp-json/wc/store/v1/products?search=pokemon&per_page=100&page={page}"))
        for p in rows:
            pr = p["prices"]
            if pr.get("currency_code") != "TRY":
                continue
            out.append(item(p["name"], int(pr["price"]) / 10 ** pr.get("currency_minor_unit", 2), p.get("is_in_stock"),
                            p["permalink"], next((i.get("thumbnail") or i.get("src") for i in p.get("images") or []), None)))
        if len(rows) < 100:
            break
    return out


# ---------- ürün sayfasını okuma ----------
def jsonld(page):
    for block in re.findall(r"<script[^>]*application/ld\+json[^>]*>(.*?)</script>", page, re.S | re.I):
        try:
            queue = [json.loads(block.strip(), strict=False)]
        except ValueError:
            continue
        while queue:
            n = queue.pop(0)
            if isinstance(n, list):
                queue.extend(n)
            elif isinstance(n, dict):
                types = n.get("@type")
                if {"Product", "ProductGroup"} & set(types if isinstance(types, list) else [types]):
                    yield n
                queue.extend(v for v in n.values() if isinstance(v, (dict, list)))


def meta(page, key):
    for tag in re.findall(r"<meta\b[^>]*>", page, re.I):
        if re.search(rf"""(?:property|name|itemprop)=["']{re.escape(key)}["']""", tag, re.I):
            m = re.search(r"""content=(["'])(.*?)\1""", tag, re.I | re.S)
            if m:
                return html.unescape(m[2])
    return None


def offers_of(p):
    todo, out = [p.get("offers")] + [v.get("offers") for v in p.get("hasVariant") or [] if isinstance(v, dict)], []
    while todo:
        o = todo.pop(0)
        if isinstance(o, list):
            todo.extend(o)
        elif isinstance(o, dict):
            if isinstance(o.get("offers"), (list, dict)):
                todo.append(o["offers"])
            out.append(o)
    return out


def parse_product(page, url):
    """(ürün, metin) döndürür; sayfa ürün sayfası değilse (None, '')."""
    title = html.unescape((re.search(r"<title[^>]*>(.*?)</title>", page, re.S | re.I) or [0, ""])[1])
    head = f"{title} {meta(page, 'og:title') or ''}".lower()
    prods = [p for p in jsonld(page) if p.get("name") and offers_of(p)]
    prods.sort(key=lambda p: html.unescape(str(p["name"])).lower().strip() not in head)  # sayfanın asıl ürünü önce
    if len(prods) > 1 and html.unescape(str(prods[0]["name"])).lower().strip() not in head:
        return None, ""  # ürün değil, liste sayfası
    if prods:
        p = prods[0]
        offers = [o for o in offers_of(p) if o.get("priceCurrency", "TRY") in ("TRY", "TL")]
        states = [str(o.get("availability") or "") for o in offers]
        live = [o for o, a in zip(offers, states) if re.search("InStock|LimitedAvailability|PreOrder|OnlineOnly", a)]
        prices = [x for x in (number(o.get("price") or o.get("lowPrice")
                                     or (o.get("priceSpecification") or {}).get("price")
                                     if not isinstance(o.get("priceSpecification"), list) else o.get("price"))
                              for o in (live or offers)) if x]
        img = p.get("image")
        img = img[0] if isinstance(img, list) and img else img
        img = (img.get("url") or img.get("contentUrl")) if isinstance(img, dict) else img
        brand = p.get("brand")
        text = " ".join(str(x) for x in (p["name"], brand, p.get("category"), p.get("description"), title))
        return item(p["name"], min(prices, default=None), bool(live) if any(states) else None, url,
                    img or meta(page, "og:image"), bool(live) and all("PreOrder" in str(o.get("availability")) for o in live)), text
    price = meta(page, "product:price:amount") or meta(page, "og:price:amount") or meta(page, "price")
    name = meta(page, "og:title")
    if price and name:
        a = (meta(page, "product:availability") or meta(page, "og:availability") or "").lower().replace(" ", "")
        stock = None if not a else ("instock" in a or "preorder" in a)
        return item(name, price, stock, url, meta(page, "og:image")), f"{name} {title} {meta(page, 'description')}"
    return None, ""


def parse_html(page, url):
    """Yapısal verisi olmayan mağazalar ("html": true): ürün başlığı ile sepet formu arasındaki fiyat ve stok yazısı."""
    m = re.search(r"<h1[^>]*>(.*?)</h1>(.*?)<form", re.sub(r"<!--.*?-->", "", page, flags=re.S), re.S)
    if not m:
        return None, ""
    strip = lambda h: re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", h))).strip()
    body = strip(re.sub(r"<(\w+)[^>]*line-through[^>]*>.*?</\1>", " ", m[2], flags=re.S))  # üstü çizili eski fiyat
    price = re.search(r"₺\s*([\d.,]+)|([\d.,]+)\s*(?:₺|TL\b)", body)
    if not price:
        return None, ""
    gone = re.search(r"tükendi|stokta (?:yok|değil)|stok yok", body, re.I)
    stock = False if gone else True if re.search(r"\bstokta\b", body, re.I) else None
    return item(strip(m[1]), number(price[1] or price[2]), stock, url, meta(page, "og:image")), strip(m[1])


# ---------- ürün adreslerini bulma ----------
def from_sitemap(c, pattern):
    queue, seen, urls = [m for m in c.robots.site_maps() or []] or [c.base + "/sitemap.xml"], set(), []
    rx = re.compile(pattern, re.I)
    while queue and len(seen) < 40 and not c.late():
        sm = queue.pop(0)
        if sm in seen:
            continue
        seen.add(sm)
        for loc in re.findall(r"<loc>\s*(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?\s*</loc>", c.get(sm), re.S):
            loc = html.unescape(loc.strip())
            if loc.split("?")[0].endswith(".xml"):
                queue.append(loc)
            elif rx.search(loc):
                urls.append(loc)
    return list(dict.fromkeys(urls))


def from_listing(c, seeds, link):
    host, rx = urllib.parse.urlsplit(c.base).netloc.removeprefix("www."), re.compile(link or ".")
    pages = []
    for seed in seeds:
        known = set()
        for n in range(1, 101):
            if c.late():
                break
            found = {}
            for href in re.findall(r"""<a\b[^>]*?href=["']([^"'#]+)""", c.get(seed.replace("{page}", str(n))), re.I):
                u = urllib.parse.urlsplit(urllib.parse.urljoin(seed, html.unescape(href.strip())))
                clean = f"{u.scheme}://{u.netloc}{u.path}".rstrip("/")
                if (u.scheme in ("http", "https") and u.netloc.removeprefix("www.") == host and u.path not in ("", "/")
                        and rx.search(clean) and not re.search(r"\.(jpe?g|png|webp|svg|pdf|css|js|xml)$", clean, re.I)):
                    found[clean] = 1
            pages.append(found)
            if "{page}" not in seed or not set(found) - known:
                break
            known |= set(found)
    if len(pages) > 3:  # her sayfada tekrar eden menü bağlantılarını ele
        count = {}
        for p in pages:
            for u in p:
                count[u] = count.get(u, 0) + 1
        return [u for u in dict.fromkeys(u for p in pages for u in p) if count[u] <= len(pages) / 2]
    return list(dict.fromkeys(u for p in pages for u in p))


def next_links(c, seeds, link):
    """Sayfa numarası yerine "sonraki" bağlantısı kullanan mağazalar."""
    urls, page, seen, todo = {}, None, set(), list(seeds)
    while (page or todo) and not c.late():
        if not page:
            page, start = todo.pop(0), len(seen)
        if page in seen or len(seen) - start >= 40:  # kategori başına en çok 40 sayfa
            page = None
            continue
        seen.add(page)
        text = c.get(page)
        for href in re.findall(r"""<a\b[^>]*?href=["']([^"'#?]+)""", text, re.I):
            u = urllib.parse.urljoin(page, html.unescape(href))
            if u.startswith(c.base + "/") and re.search(link or ".", u):
                urls[u] = 1
        m = re.search(r"""href=["']([^"']*direction=next[^"']*)""", text)
        page = m and urllib.parse.urljoin(page, html.unescape(m[1]))
        if page and not page.startswith(c.base + "/"):
            page = None
    return list(urls)


def pages(c, shop, old):
    urls = (next_links if shop.get("next_links") else from_listing)(c, shop["seeds"], shop.get("link")) if shop.get("seeds") else from_sitemap(c, shop.get("sitemap", "pokemon"))
    if not urls:
        c.info = {"candidates": 0}
        return []
    host = lambda u: urllib.parse.urlsplit(u).netloc.lower().removeprefix("www.")
    away = {host(u) for u in urls} - {host(c.base)}
    urls = [u for u in urls if host(u) == host(c.base)]
    if away and not urls:  # mağaza adres değiştirmiş olabilir: doğrulanmadan başka siteye bağlantı verme
        raise RuntimeError("ürünler başka adreste: " + ", ".join(sorted(away)[:3]))
    prev = {p["url"]: p for p in old}
    week = (datetime.now(timezone.utc) - timedelta(days=7)).isoformat()
    skip = {u: t for u, t in c.skip.items() if t > week and not known_set(urllib.parse.urlsplit(u).path.replace("-", " "))}  # Pokémon ürünü olmadığı bilinen sayfalar
    urls = [u for u in urls if u not in skip]
    # önce hiç görülmeyenler, sonra en uzun süredir bakılmayanlar
    order = sorted(urls, key=lambda u: prev[u].get("checked") or "" if u in prev else "")
    out, fails = {}, 0
    for url in order[:shop.get("max", 500)]:
        if c.late() or fails >= 8:
            break
        try:
            p, text = (parse_html if shop.get("html") else parse_product)(c.get(url), url)
            fails = 0
        except urllib.error.HTTPError as e:
            if e.code in (404, 410):
                prev.pop(url, None)
            else:
                fails += 1
            continue
        except Exception as e:
            fails += 1
            print("   atlandı:", url, repr(e)[:120], file=sys.stderr)
            continue
        if p and (KEY.search(text) or shop.get("only_pokemon") or known_set(p["name"])) and not OTHER.search(p["name"]):
            if shop.get("stock_unverified"):
                p["stock"] = None
            out[url] = {**p, "checked": now()}
        else:
            prev.pop(url, None)
            skip[url] = now()
    c.skip = skip
    c.info = {"candidates": len(urls), "complete": all(u in out or u in prev or u in skip for u in urls)}
    if not out and fails:
        raise RuntimeError("ürün sayfaları okunamadı")
    limit = (datetime.now(timezone.utc) - timedelta(days=KEEP_DAYS)).isoformat()
    for url in urls:  # bu turda sıra gelmeyenler
        if url not in out and url in prev and (prev[url].get("checked") or "") > limit:
            out[url] = prev[url]
    return list(out.values())


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def crawl_shop(shop, old=(), skip=None, info=None):
    info = {} if info is None else info
    try:
        c = Client(shop)
        c.skip, c.info = dict(skip or {}), {}
    except Blocked as e:
        return None, [], "blocked", str(e)
    except Exception as e:
        return None, [], "error", str(e)
    errors = []
    custom = shop.get("seeds") or shop.get("sitemap")
    for name, method in ([] if custom else [("shopify", shopify), ("woocommerce", woocommerce)]) + [("pages", None)]:
        try:
            found = method(c) if method else pages(c, shop, old)
            info.update(c.info, skip=c.skip)
            if found:
                return name, found, None, None
            errors.append(f"{name}: ürün yok")
        except urllib.error.HTTPError as e:
            if e.code in (401, 403) and name == "pages":
                return None, [], "blocked", f"HTTP {e.code}"
            errors.append(f"{name}: HTTP {e.code}")
        except Exception as e:
            errors.append(f"{name}: {e}")
    status = "empty" if all(e.endswith("ürün yok") for e in errors) else "error"
    return None, [], status, "; ".join(errors)


def merge(shop, prev, res, stamp, info=None):
    method, products, status, detail = res
    path = lambda u: urllib.parse.urlsplit(u).path.rstrip("/")  # alan adı değişse de aynı ürünü tanı
    before = {path(p["url"]): p for p in prev.get("products", [])}
    if status:
        products, updated = list(before.values()), prev.get("updated")
        if (updated or "") < (datetime.now(timezone.utc) - timedelta(days=KEEP_DAYS)).isoformat():
            products = []
    else:
        updated = stamp
    for p in products:
        b = before.get(path(p["url"]))
        p.setdefault("checked", updated)
        if b is None:
            p["first"] = stamp if before and prev.get("complete") else None
        elif b is not p:
            p["first"] = b.get("first")
            if b.get("price") and p["price"] and abs(p["price"] / b["price"] - 1) >= 0.01:  # kur oynaması fiyat değişikliği değil
                p["was"], p["changed"] = b["price"], stamp
            elif b.get("was"):
                p["was"], p["changed"] = b["was"], b.get("changed")
        enrich(p)
    info = {"complete": not status, "skip": prev.get("skip", {}), **(info or {})}
    products = [p for p in products if not OTHER.search(p["name"])]
    return {**info, "name": shop["name"], "url": shop["url"], "method": method, "updated": updated,
            "status": status or "ok", "detail": detail, "products": products}


def main():
    shops = json.loads((ROOT / "shops.json").read_text("utf-8"))
    path = ROOT / "docs" / "data.json"
    old = {s["url"]: s for s in json.loads(path.read_text("utf-8"))["shops"]} if path.exists() else {}
    stamp = now()
    with ThreadPoolExecutor(len(shops)) as ex:  # her mağazaya tek kanaldan, mağazalar birbirine paralel
        infos = [{} for _ in shops]
        results = list(ex.map(lambda s, i: crawl_shop(s, old.get(s["url"], {}).get("products", []),
                                                      old.get(s["url"], {}).get("skip"), i), shops, infos))
    data = [merge(s, old.get(s["url"], {}), r, stamp, i) for s, r, i in zip(shops, results, infos)]
    for s in data:
        p = s["products"]
        print(f"{s['name']:24}{s['status']:9}{s['method'] or '-':12}{len(p):5} ürün {sum(x['stock'] is True for x in p):5} stokta "
              f"{sum(x['price'] is None for x in p):4} fiyatsız {s['detail'] or ''}")
    path.parent.mkdir(exist_ok=True)
    for x in data:
        for p in x["products"]:
            p.pop("image", None)
    path.write_text(json.dumps({"generated": now(), "shops": data}, ensure_ascii=False, separators=(",", ":")), "utf-8")
    if all(s["status"] != "ok" for s in data):
        sys.exit("Hiçbir mağaza okunamadı")


if __name__ == "__main__":
    main()
