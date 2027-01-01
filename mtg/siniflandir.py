"""Magic: The Gathering kapalı ürünlerini ayıklar, türünü bulur ve mağazalar arasında eşleştirir."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
import classify

# görünen ad: adında aranacak kalıp
SETS = {
    "Marvel Super Heroes": r"marvel'?s? super heroes", "The Hobbit": r"hobbit", "Star Trek": r"star trek",
    "Final Fantasy": r"final fantasy", "Marvel's Spider-Man": r"spider-man", "Avatar: The Last Airbender": r"avatar|last airbender",
    "Teenage Mutant Ninja Turtles": r"ninja turtles|\btmnt\b|magic turtles", "Secrets of Strixhaven": r"secrets of strixhaven",
    "Reality Fracture": r"reality fracture", "Nauctis: The Sunken Realm": r"nauctis", "Lorwyn Eclipsed": r"lorwyn eclipsed",
    "Edge of Eternities": r"edge of eternities", "Tarkir: Dragonstorm": r"dragonstorm", "Aetherdrift": r"aetherdrift",
    "Innistrad Remastered": r"innistrad remastered", "Foundations": r"foundations", "Duskmourn": r"duskmourn",
    "Bloomburrow": r"bloomburrow", "Assassin's Creed": r"assassin'?s'? creed", "Modern Horizons 3": r"modern horizons (3|iii)",
    "Outlaws of Thunder Junction": r"thunder junction", "Murders at Karlov Manor": r"karlov manor",
    "Ravnica Remastered": r"ravnica remastered", "The Lost Caverns of Ixalan": r"caverns of ixalan", "Doctor Who": r"(doctor|dr\.?) who",
    "Wilds of Eldraine": r"wilds of eldraine", "Commander Masters": r"commander masters",
    "The Lord of the Rings": r"lord of the rings|middle[- ]earth|\blotr\b", "March of the Machine: The Aftermath": r"aftermath",
    "March of the Machine": r"march of the machine(?!:? (the )?aftermath)", "Phyrexia: All Will Be One": r"all will be one",
    "Dominaria Remastered": r"dominaria remastered", "Dominaria United": r"dominaria united", "The Brothers' War": r"brothers'? war",
    "Fallout": r"fallout", "Warhammer 40,000": r"warhammer", "Double Masters 2022": r"double masters 2022",
}
# Commander destelerinde eşleşme için destenin kendi adı da gerekir
DECKS = ["avengers assemble", "doom prevails", "fantastic four", "wakanda forever", "limit break", "revival trance", "counter blitz",
         "scions & spellcraft", "lorehold spirit", "prismari artistry", "quandrix unlimited", "silverquill influence",
         "witherbloom pestilence", "abzan armor", "jeskai striker", "mardu surge", "sultai arisen", "temur roar", "turtle power",
         "multiverse reforged", "creative energy", "graveyard overdrive", "tricky terrain", "eldrazi incursion", "blast from the past",
         "paradox power", "timey-wimey", "masters of evil", "blood in the water", "merfolk regiment", "seal the deal",
         "terrors of the abyss", "counter intelligence", "world shaper", "blight curse", "dance of the elements"]
REJECT = re.compile(r"sleeve|playmat|deck ?box|\bbinder|album|toploader|kilif|one-touch|protector|acrylic|akrilik|funko|figur|legends ser|"
                    r"noble collection|simagic|topps|lorcana|pokemon|yu-?gi|one piece|riftbound|digimon|star wars: unlimited|"
                    r"final fantasy (tcg|trading)|\bopus\b|base set|\bjungle\b|\bpsa\b|cond:|\[foil|\[en\]|\bart card|"
                    r"\(foil|borderless|showcase|(spider-man|super heroes|hobbit|trek|fantasy) \d{1,3}$|#\s?\w*\d| - \d+ - |\b\d+/\d+\b|secret lair: .*\(\d{3,}")
SURE = re.compile(r"magic[\s:\-–|®]*(the)?[\s\-]*gathering|\bmtg\b", re.I)
UNIQUE = re.compile(r"\b(play|collector'?s?|jumpstart|beyond) boosters?\b|commander deck|scene box|pizza bundle")
TYPES = ["Play Booster Kutusu", "Play Booster Paketi", "Collector Booster Kutusu", "Collector Booster Paketi", "Commander Destesi",
         "Bundle", "Prerelease", "Başlangıç Seti", "Diğer Booster", "Özel Kutu"]


def norm(name):
    n = classify.norm(name.replace("’", "'").replace("–", "-").replace("®", ""))
    return n.replace("superheroes", "super heroes").replace("spiderman", "spider-man").replace("spider man", "spider-man")


def kind(n, price=None):
    """Kapalı ürünün türü; tekli kart ve aksesuar için None."""
    if REJECT.search(n):
        return None
    box = re.search(r"\bbox\b|display|kutu", n)
    pack = re.search(r"\bpacka?\b|paket", n)
    for word, title, limit in ((r"collector'?s? booster", "Collector Booster", 15000), (r"play booster", "Play Booster", 5000)):
        if re.search(word, n):  # ne kutu ne paket yazıyorsa fiyat ayırır
            return title + (" Kutusu" if box or (not pack and (price or 0) >= limit) else " Paketi")
    if re.search(r"jumpstart|(draft|set|beyond) booster|booster", n):
        return "Diğer Booster"
    if re.search(r"bundle|fat pack", n):
        return "Bundle"
    if re.search(r"commander (deck|deste)|commander masters", n):
        return "Commander Destesi"
    if re.search(r"pre-?release", n):
        return "Prerelease"
    if re.search(r"beginner|starter|baslangic", n):
        return "Başlangıç Seti"
    if re.search(r"secret lair|scene box|draft night|\bdeck\b|\bdeste|gift box|team-up", n):
        return "Özel Kutu"
    return None


def sets_in(n):
    return [s for s, rx in SETS.items() if re.search(rx, n)]


def group(n, typ, lang):
    """Yalnızca güvenle eşleşen standart ürünler için anahtar döndürür."""
    found = sets_in(n)
    if len(found) != 1 or re.search(r"\bcase\b|omega|sleeved|\b[2-9][- ]?(pack|paket)|\+|hasarli|yirtik|ezik|damaged|premium edition|secret lair bundle", n):
        return None
    name, extra = found[0], ""
    if typ == "Commander Destesi":
        deck = [d for d in DECKS if d in n.replace(" and ", " & ")]
        if len(deck) != 1:
            return None
        typ = "Commander Deck – " + deck[0].title().replace(" Of ", " of ").replace(" The ", " the ").replace(" From ", " from ").replace(" In ", " in ")
        extra = " (Collector's Edition)" if re.search(r"collector", n) else ""
    elif typ == "Bundle":
        typ = next((t for rx, t in ((r"gift", "Gift Bundle"), (r"pizza", "Pizza Bundle"), (r"chocobo", "Chocobo Bundle"),
                                    (r"finish line", "Finish Line Bundle")) if re.search(rx, n)), "Bundle")
    elif typ == "Başlangıç Seti":
        typ = "Beginner Box" if "beginner" in n else "Starter Kit"
    elif typ == "Diğer Booster":
        if "jumpstart" not in n:
            return None
        typ = "Jumpstart Booster " + ("Kutusu" if re.search(r"\bbox\b|display|kutu", n) else "Paketi" if re.search(r"\bpack\b|paket", n) else "")
        if typ.endswith(" "):
            return None
    elif typ == "Özel Kutu":
        if "draft night" not in n:
            return None
        typ = "Draft Night"
    return f"{name} {typ}{extra} · {lang}"


def enrich(p):
    n = norm(p["name"])
    p["type"], p["lang"] = kind(n, p.get("price")) or "Özel Kutu", classify.language(n)
    p["group"] = group(n, p["type"], p["lang"])
    p["preorder"] = p.get("preorder") or bool(p["stock"] and re.search(r"on siparis|pre-?order", n))
    return p


def known(name):
    """Adında Magic yazmasa da Magic ürünü olduğu anlaşılanlar."""
    n = norm(name)
    return not REJECT.search(n) and bool(UNIQUE.search(n) or (kind(n) and sets_in(n) and re.search(r"bundle|booster|pre-?release", n)))


class NotSealed:
    """crawl.OTHER yerine geçer: kapalı Magic ürünü olmayan adlarda doğru döner."""
    @staticmethod
    def search(name):
        return kind(norm(name)) is None
