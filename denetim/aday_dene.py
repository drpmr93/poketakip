#!/usr/bin/env python3
"""Aday mağazaları siteye eklemeden dener; sonucu yalnızca günlüğe yazar."""
import json, re, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))
import crawl
from classify import enrich
crawl.BUDGET = 420

def probe(url):
    info = {}
    m, ps, st, detail = crawl.crawl_shop({"name": url, "url": url, "max": 60}, info=info)
    try:
        c = crawl.Client({"url": url})
        page = c.get(url + "/")
        text = re.sub(r"<(script|style).*?</\1>|<[^>]+>", " ", page, flags=re.S | re.I)
        sm = {}
        for loc in crawl.from_sitemap(c, ".") if st else []:
            k = "/".join(loc.split("/")[3:5])[:40]; sm[k] = sm.get(k, 0) + 1
        firm = {"ltd/aş": bool(re.search(r"ltd|limited|a\.ş|anonim|şti", text, re.I)), "mesafeli": "mesafeli" in text.lower(), "tel": (re.findall(r"(?:\+90|0)[ (]*[2-58]\d\d[ )]*\d{3}[ ]?\d\d[ ]?\d\d", text) or [""])[0]}
        plat = [p for p in ("shopify", "woocommerce", "ikas", "ideasoft", "ticimax", "tsoft", "wix", "opencart", "platinmarket", "shopier") if p in page.lower()]
    except Exception as e:
        firm, plat, sm = {"hata": str(e)[:80]}, [], {}
    for p in ps: enrich(p)
    return url, m, ps, st, detail, info, firm, plat, sm

urls = json.loads((Path(__file__).parent / "adaylar.json").read_text("utf-8"))
with ThreadPoolExecutor(len(urls)) as ex:
    for url, m, ps, st, detail, info, firm, plat, sm in ex.map(probe, urls):
        print("##", url, st or "ok", m, len(ps), "aday", info.get("candidates"), "stokta", sum(p["stock"] is True for p in ps), "bilinmiyor", sum(p["stock"] is None for p in ps), "fiyatsız", sum(not p["price"] for p in ps), "| grup", sum(bool(p["group"]) for p in ps), "|", firm, plat, (detail or "")[:150])
        for p in ps[::max(1, len(ps) // 5)][:5]: print("   ", p["name"][:75], "|", p["price"], p["stock"], p["type"])
        if sm: print("    sitemap:", dict(sorted(sm.items(), key=lambda x: -x[1])[:8]))
