import json, re, sys
sys.path.insert(0, ".")
import crawl
c = crawl.Client({"url": "https://www.phdcollectibles.com"})
u = crawl.from_listing(c, ["https://www.phdcollectibles.com/kategori/magic-the-gathering"], "/urun/")
print(len(u), u[:60])
k = [x for x in u if re.search("booster|bundle|deck|box|magic|mtg", x)][:4]
for x in k:
    h = c.get(x); print(x, crawl.parse_product(h, x)[0], [json.dumps(j, ensure_ascii=False)[:500] for j in crawl.jsonld(h)][:2], re.findall(r"<title>.*?</title>", h)[:1], len(h))
