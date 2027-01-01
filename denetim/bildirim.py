#!/usr/bin/env python3
"""Son bildirim diliminde (Türkiye 08:30, 14:30, 20:30) sitede ne değiştiğini git geçmişinden yazar.
Dilimler sabit olduğu için görev biraz geç çalışsa da hiçbir değişiklik atlanmaz veya iki kez bildirilmez."""
import json
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit

ROOT, TR = Path(__file__).parent.parent, timezone(timedelta(hours=3))
SEALED = {"Booster Box", "Elite Trainer Box", "Booster Bundle", "Booster Pack", "Koleksiyon kutusu", "Tin", "Blister",
          "Play Booster Kutusu", "Play Booster Paketi", "Collector Booster Kutusu", "Collector Booster Paketi", "Commander Destesi",
          "Bundle", "Prerelease", "Başlangıç Seti", "Diğer Booster", "Özel Kutu"}


def slots(now):
    now = now.astimezone(TR)
    day = now.replace(hour=0, minute=0, second=0, microsecond=0)
    s = [day + timedelta(days=d, hours=h, minutes=30) for d in (-2, -1, 0) for h in (8, 14, 20)]
    return [x for x in s if x <= now][-2:]


def tl(v):
    return f"{v:,.0f} TL".replace(",", ".")


def changes(a, b):
    """İki veri dosyası arasındaki farklar: (mağaza, stok, indirim, zam, yeni)."""
    path = lambda u: urlsplit(u).path.rstrip("/")
    A, B = ({s["name"]: s for s in d["shops"]} for d in (a, b))
    shops, stock, down, up, new = [], [], [], [], []
    for n in B.keys() - A.keys():
        shops.append(f"{n} listeye eklendi")
    for n in A.keys() - B.keys():
        shops.append(f"{n} listeden çıktı veya adı değişti")
    for n in sorted(A.keys() & B.keys()):
        x, y = A[n], B[n]
        if x["status"] == "ok" != y["status"]:
            shops.append(f"{n} artık okunamıyor, sitede görünmüyor ({y.get('detail') or y['status']})")
        elif y["status"] == "ok" != x["status"]:
            shops.append(f"{n} yeniden okunuyor, siteye döndü")
        if x["status"] != "ok" or y["status"] != "ok":
            continue
        old = {path(p["url"]): p for p in x["products"]}
        for p in y["products"]:
            q, live = old.get(path(p["url"])), p["stock"] is True
            row = (p["type"] in SEALED, n, p["name"][:80], p["price"], p["url"])
            if q is None:
                if live and p.get("first"):
                    new.append((*row, None))
                continue
            if live and q["stock"] is False:
                stock.append((*row, None))
            if live and p["price"] and q["price"] and abs(r := p["price"] / q["price"] - 1) >= 0.05:
                (down if r < 0 else up).append((*row, q["price"]))
    return shops, stock, down, up, new


def show(title, rows, limit=12):
    if not rows:
        return []
    ratio = lambda r: r[3] / r[5] if r[5] else 1
    rows = sorted(rows, key=lambda r: (not r[0], ratio(r)))
    out = [f"{title}: {len(rows)}"]
    for _, shop, name, price, url, was in rows[:limit]:
        out.append(f"- {shop}: {name} | {tl(was) + ' -> ' if was else ''}{tl(price) if price else 'fiyat yok'} | {url}")
    if len(rows) > limit:
        out.append(f"- ve {len(rows) - limit} ürün daha")
    return out + [""]


def git(*a):
    return subprocess.run(["git", "-C", str(ROOT), *a], capture_output=True, text=True, check=True).stdout


def at(t, file):
    """Dosyanın o andaki hâli; o sırada henüz yoksa None."""
    rev = git("rev-list", "-1", f"--before={t.isoformat()}", "HEAD", "--", file).strip()
    return json.loads(git("show", f"{rev}:{file}")) if rev else None


def report(title, file, start, end, now):
    a, b, last = at(start, file), at(end, file), at(now, file)
    if last is None:
        return
    print(f"\n=== {title} ===")
    age = (now - datetime.fromisoformat(last["generated"])).total_seconds() / 3600
    ok = [s for s in (b or last)["shops"] if s["status"] == "ok"]
    print(f"Durum: {len(ok)} mağaza, {sum(len(s['products']) for s in ok)} ürün, "
          f"{sum(p['stock'] is True for s in ok for p in s['products'])} stokta. Son tarama {age:.1f} saat önce.")
    if age > 10:
        print(f"SORUN: veriler {age:.0f} saattir yenilenmedi, taramalar durmuş olabilir.")
    if a is None or b is None:
        print("Bu bölüm yeni, karşılaştırılacak önceki veri yok.")
        return
    if a["generated"] == b["generated"]:
        print("SORUN: bu dönemde hiç yeni tarama yapılmadı.")
    shops, stock, down, up, new = changes(a, b)
    print()
    lines = ([f"Mağaza değişiklikleri: {len(shops)}"] + [f"- {s}" for s in shops] + [""] if shops else [])
    lines += show("Yeniden stoğa girenler", stock) + show("Fiyatı en az %5 düşenler", down)
    lines += show("Yeni ürünler", new) + show("Fiyatı en az %5 artanlar", up, 5)
    print("\n".join(lines) or "Değişiklik yok.")


def main(now=None):
    now = now or datetime.now(timezone.utc)
    start, end = slots(now)
    print(f"Dönem: {start:%d.%m %H:%M} - {end:%d.%m %H:%M} (Türkiye saati)")
    for title, file in (("Pokémon", "docs/data.json"), ("Magic", "docs/mtg.json")):
        report(title, file, start, end, now)


if __name__ == "__main__":
    main()
