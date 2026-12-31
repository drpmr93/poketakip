import re, sys, urllib.parse
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))
import crawl
c = crawl.Client({"url": "https://goblin-store.com"})
B = "https://goblin-store.com/categories/koleksiyon-kart-oyunlari/pokemon"
def links(p): return list(dict.fromkeys(urllib.parse.urljoin(B, h) for h in re.findall(r"""href=["']([^"'#]+)""", p)))
home = c.get(B); cats = [x for x in links(home) if x.startswith(B)]; allp = {}
for u in cats:
    for n in (1, 2):
        l = [x for x in links(c.get(f"{u}?page={n}")) if "/products/" in x]; new = [x for x in l if x not in allp]; allp.update(dict.fromkeys(l, u))
        print("KAT", u.replace(B, ""), n, len(l), len(new))
print("TOPLAM", len(allp))
shown = {}
for u in allp:
    p = c.get(u); i = p.find("<h1"); b = p[i:i+6000]; b = b[:b.find("<form")] if "<form" in b else b
    t = re.sub(r"\s+", " ", re.sub(r"<!--.*?-->", "", b)); txt = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", t)).strip()
    before = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", p[max(0, i-900):i])).strip()[-60:]
    print("U", u.split("/")[-1], "|", txt[:200], "|", before, "|", bool(re.search("Sepete Ekle", p)))
    k = (len(re.findall("₺", txt)), re.sub("[^a-zçğıöşü ]", "", txt[-25:].lower()))
    if k not in shown: shown[k] = 1; print("HAM", t[:1500])
print("IMG", re.findall(r'<meta[^>]*image[^>]*>|<img[^>]*src="[^"]*(?:storage|product)[^"]*"', p)[:5])
