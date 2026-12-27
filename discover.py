#!/usr/bin/env python3
"""Yeni mağaza adaylarını adaylar.md dosyasına yazar. BRAVE_API_KEY gerekir."""
import json, os, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).parent
QUERIES = ["pokemon tcg booster box satın al", "pokemon elite trainer box TL",
           "orijinal pokemon kartı mağazası", "pokemon tcg ön sipariş Türkiye",
           "pokemon kart dükkanı Ankara İzmir Bursa Antalya"]
SKIP = ("instagram.", "facebook.", "youtube.", "tiktok.", "x.com", "twitter.", "reddit.",
        "wikipedia.", "eksisozluk.", "amazon.", "hepsiburada.", "trendyol.", "n11.",
        "sahibinden.", "vakkorama.", "toyko.", "binderim.", "pokemon.com")


def host(url):
    return urllib.parse.urlsplit(url).netloc.lower().removeprefix("www.")


def main():
    key = os.environ.get("BRAVE_API_KEY")
    if not key:
        print("BRAVE_API_KEY yok, keşif atlandı.")
        return
    path = ROOT / "adaylar.md"
    text = path.read_text("utf-8") if path.exists() else (
        "# Yeni mağaza adayları\nUygun olanları shops.json dosyasına ekleyin.\n\n")
    known = {host(s["url"]) for s in json.loads((ROOT / "shops.json").read_text("utf-8"))}
    for q in QUERIES:
        url = "https://api.search.brave.com/res/v1/web/search?" + urllib.parse.urlencode(
            {"q": q, "country": "TR", "count": 20})
        req = urllib.request.Request(url, headers={"X-Subscription-Token": key})
        with urllib.request.urlopen(req, timeout=25) as r:
            results = json.load(r).get("web", {}).get("results", [])
        for x in results:
            h = host(x["url"])
            if not h or h in known or any(s in h for s in SKIP) or f"//{h}" in text:
                continue
            title = x.get("title", h).replace("[", "(").replace("]", ")")
            text += f"- [{title}](https://{h})\n"
            known.add(h)
    path.write_text(text, "utf-8")


if __name__ == "__main__":
    main()
