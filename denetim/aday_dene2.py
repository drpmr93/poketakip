import re, sys, urllib.parse, collections
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))
import crawl
c = crawl.Client({"url": "https://goblin-store.com"})
B = "https://goblin-store.com/categories/koleksiyon-kart-oyunlari/pokemon"
def links(p): return list(dict.fromkeys(urllib.parse.urljoin(B, h) for h in re.findall(r"""href=["']([^"'#]+)""", p)))
print("## https robots", c.get("https://goblin-store.com/robots.txt")[:300].replace("\n", " / ") if True else "")
seen = {}
for q in ("", "?page=2", "?page=3", "?page=9"):
    try:
        p = c.get(B + q); l = links(p); new = [x for x in l if x not in seen]; seen.update(dict.fromkeys(l))
        print("LISTE", q, len(p), len(l), "yeni", len(new), collections.Counter("/".join(urllib.parse.urlsplit(x).path.split("/")[:2]) for x in new).most_common(8)); print("   ", [x for x in new if "categories" not in x][:12], [x for x in l if "page=" in x][:8])
    except Exception as e: print("LISTE", q, e)
prod = [x for x in seen if re.search(r"/(products?|urun)/", x)]
print("urun", len(prod))
for u in prod[:8]:
    p = c.get(u); r, _ = crawl.parse_product(p, u)
    print("URUN", u, r and (r["name"], r["price"], r["stock"], r["image"]), "ld", len(crawl.jsonld(p)), re.findall(r"(?i)(tükendi|stokta[^<]{0,20}|sepete ekle|add to cart|out of stock)", p)[:6], re.findall(r'<meta[^>]*(?:price|availab)[^>]*>', p)[:4])
if prod:
    p = c.get(prod[0]); i = p.find("₺"); print("HAM", re.sub(r"\s+", " ", p[max(0, i-1800):i+1200]))
for u in ("terms-conditions", "shipping-returns", "privacy-policy"):
    try:
        t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", c.get("https://goblin-store.com/" + u))); print(u, [t[max(0, m.start()-80):m.end()+120] for m in re.finditer(r"(?i)unvan|vergi|ltd|şti|a\.ş|şirket", t)][:6])
    except Exception as e: print(u, e)
