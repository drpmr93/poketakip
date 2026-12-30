#!/usr/bin/env python3
"""Aday mağazaların satıcı bilgisini ve ürün adresi yapısını günlüğe yazar; siteyi değiştirmez."""
import html, json, random, re, sys, urllib.parse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))
import crawl
crawl.BUDGET = 300
IDENT = re.compile(r"unvan|ünvan|vergi|mersis|ticaret sicil|ltd|limited|a\.ş|anonim|şti|şahıs|adres|satıcı", re.I)

def text(p):
    p = re.sub(r"<(script|style|noscript).*?</\1>", " ", p, flags=re.S | re.I)
    return [re.sub(r"\s+", " ", x).strip() for x in html.unescape(re.sub(r"<[^>]+>", "\n", p)).split("\n") if x.strip()]

def probe(url):
    out = []
    try:
        c = crawl.Client({"url": url}); home = c.get(url + "/")
        out.append("  başlık: " + " | ".join(re.findall(r"<title[^>]*>([^<]*)", home)[:1] + re.findall(r'og:site_name[^>]*content="([^"]*)', home)[:1] + sorted(set(re.findall(r"(?i)pokegems|rawdy", home)))))
        links = [urllib.parse.urljoin(url + "/", h) for h in re.findall(r"""href=["']([^"'#]+)""", home)]
        pick = list(dict.fromkeys(l for l in links if re.search(r"mesafeli|iletisim|contact|legal|hakkimizda|bize-ulasin|on-bilgilendirme", l, re.I) and urllib.parse.urlsplit(l).netloc.endswith(urllib.parse.urlsplit(url).netloc.removeprefix("www."))))[:5]
        for l in pick:
            try:
                t = text(c.get(l)); hit = []
                for i, x in enumerate(t):
                    if IDENT.search(x) and len(x) < 160: hit.append(" / ".join(t[i:i + 2])[:170])
                out.append(f"  {l}: " + " || ".join(dict.fromkeys(hit[:9])))
            except Exception as e: out.append(f"  {l}: {e}")
        locs = crawl.from_sitemap(c, ".")
        key = [l for l in locs if re.search("pokemon|booster|elite-trainer", l, re.I)]
        random.seed(1); out.append(f"  sitemap toplam {len(locs)}, anahtar {len(key)}: {[l.replace(url, '') for l in random.sample(key or locs, min(6, len(key or locs)))]}")
        for l in random.sample(key, min(8, len(key))):
            try:
                p, _ = crawl.parse_product(c.get(l), l); out.append(f"  ürün: {p and (p['name'][:70], p['price'], p['stock'])} {l}")
            except Exception as e: out.append(f"  ürün: {l} {e}")
        for m in ("from_shopify", "from_woo"):
            f = getattr(crawl, m, None)
            if f:
                try: r = f(c); out.append(f"  {m}: {len(r or [])} ürün, stokta {sum(p['stock'] is True for p in r or [])}, örnek {[(p['name'][:50], p['price'], p['stock']) for p in (r or [])[:6]]}")
                except Exception as e: out.append(f"  {m}: {repr(e)[:120]}")
    except Exception as e: out.append(f"  HATA {e}")
    return url, out

urls = json.loads((Path(__file__).parent / "adaylar.json").read_text("utf-8"))
with ThreadPoolExecutor(len(urls)) as ex:
    for url, out in ex.map(probe, urls):
        print("##", url)
        for l in out: print(l)
