#!/usr/bin/env python3
"""Canlı siteyi denetler. Sorun varsa rapor.md yazar ve 1 ile çıkar."""
import json
import random
import subprocess
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).parent
UA = "Kartkaca-denetim/1.0 (+https://github.com/drpmr93/poketakip)"


def fetch(url, limit=20_000_000):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Cache-Control": "no-cache"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read(limit)


def yesterday():
    """Yaklaşık bir gün önceki veri; bulunamazsa None."""
    try:
        rev = subprocess.run(["git", "rev-list", "-1", "--before=24 hours ago", "HEAD", "--", "docs/data.json"],
                             capture_output=True, text=True, check=True).stdout.strip()
        return json.loads(subprocess.run(["git", "show", f"{rev}:docs/data.json"], capture_output=True, check=True).stdout) if rev else None
    except (subprocess.CalledProcessError, ValueError):
        return None


def check(cfg, get=fetch, before=None, now=None, rng=random):
    """(sorunlar, notlar) döndürür."""
    now, bad, notes = now or datetime.now(timezone.utc), [], []
    site = cfg["site"].rstrip("/") + "/"
    try:
        page = get(site).decode("utf-8", "replace")
        if 'id="list"' not in page or "data.json" not in page:
            bad.append("Ana sayfa açılıyor ama içeriği beklenen gibi değil.")
    except Exception as e:
        return [f"Site açılmıyor: {e}"], notes
    try:
        data = json.loads(get(site + "data.json"))
        shops = data["shops"]
    except Exception as e:
        return bad + [f"Ürün verisi okunamıyor: {e}"], notes
    age = (now - datetime.fromisoformat(data["generated"])).total_seconds() / 3600
    if age > cfg["en_fazla_saat"]:
        bad.append(f"Veriler {age:.0f} saattir yenilenmedi.")
    live = [s for s in shops if s.get("status") == "ok" and s["products"]]
    if len(live) < cfg["en_az_magaza"]:
        bad.append(f"Yalnızca {len(live)} mağaza okunabiliyor.")
    old = {s["name"]: s for s in (before or {}).get("shops", []) if s.get("status") == "ok" and s["products"]}
    names = {s["name"] for s in live}
    listed = {s["name"] for s in shops}  # bilerek çıkarılan veya adı değişen mağaza sorun değil
    for name in old:
        if name in listed and name not in names:
            bad.append(f"{name}: dün okunuyordu, son taramada okunamadı.")
    for s in live:
        n, prev = len(s["products"]), len(old.get(s["name"], {}).get("products", []))
        if prev >= 10 and n < prev * (1 - cfg["azami_dusus"]):
            bad.append(f"{s['name']}: ürün sayısı {prev} iken {n} oldu.")
        if n >= 10 and sum(not p["price"] for p in s["products"] if p["stock"]) > n / 2:
            bad.append(f"{s['name']}: stoktaki ürünlerin çoğunun fiyatı okunamıyor.")
    pool = [p for s in live for p in s["products"] if p["stock"]]
    dead = []
    for p in rng.sample(pool, min(cfg["ornek_baglanti"], len(pool))):
        try:
            get(p["url"], 1000)
        except urllib.error.HTTPError as e:
            if e.code in (404, 410):
                dead.append(p["url"])
        except Exception:
            pass  # geçici bağlantı sorunu sayılmaz
    if len(dead) >= 2:
        bad.append("Açılmayan ürün bağlantıları: " + ", ".join(dead))
    notes.append(f"{len(live)} mağaza, {sum(len(s['products']) for s in live)} ürün, veriler {age:.1f} saatlik.")
    if cfg.get("en_az_magic_magaza"):
        try:
            magic = json.loads(get(site + "mtg.json"))
            hours = (now - datetime.fromisoformat(magic["generated"])).total_seconds() / 3600
            ok = [s for s in magic["shops"] if s.get("status") == "ok" and s["products"]]
            if hours > cfg["en_fazla_saat"]:
                bad.append(f"Magic verileri {hours:.0f} saattir yenilenmedi.")
            if len(ok) < cfg["en_az_magic_magaza"]:
                bad.append(f"Magic bölümünde yalnızca {len(ok)} mağaza okunabiliyor.")
            notes.append(f"Magic: {len(ok)} mağaza, {sum(len(s['products']) for s in ok)} ürün, veriler {hours:.1f} saatlik.")
        except Exception as e:
            bad.append(f"Magic verisi okunamıyor: {e}")
    return bad, notes


def main():
    bad, notes = check(json.loads((HERE / "ayar.json").read_text("utf-8")), before=yesterday())
    text = "\n".join((["Denetimde bulunan sorunlar:", ""] + [f"- {b}" for b in bad] if bad else ["Sorun yok."]) + [""] + notes)
    Path("rapor.md").write_text(text + "\n", "utf-8")
    print(text)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
