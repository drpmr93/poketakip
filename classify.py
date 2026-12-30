"""Ürün adından tür, dil ve set çıkarır; aynı ürünü mağazalar arasında eşleştirir."""
import re
import unicodedata

SETS = """30th celebration|delta reign|pitch black|chaos rising|perfect order|ascended heroes|phantasmal flames
mega evolution|black bolt|white flare|destined rivals|journey together|prismatic evolutions|surging sparks
stellar crown|shrouded fable|twilight masquerade|temporal forces|paldean fates|paradox rift|obsidian flames
paldea evolved|crown zenith|silver tempest|lost origin|pokemon go|astral radiance|brilliant stars
fusion strike|celebrations|evolving skies|chilling reign|battle styles|shining fates|vivid voltage
aura seeker|storm emeralda|abyss eye|ninja spinner|nihil zero|mega dream|inferno x|mega brave|mega symphonia
glory of team rocket|heat wave arena|battle partners|terastal festival|super electric breaker|paradise dragona
stellar miracle|night wanderer|mask of change|crimson haze|wild force|cyber judge|shiny treasure|future flash
ancient roar|raging surf|ruler of the black flame|snow hazard|clay burst|triplet beat|vstar universe
paradigm trigger|gem pack|terastal gathering|blade awakening|chasing glory|brilliant illusions|151"""
SETS = [s for line in SETS.splitlines() for s in line.split("|")]
ALIASES = {"prismatic evolution ": "prismatic evolutions ", "battle partner ": "battle partners ",
           "abyys": "abyss eye", "abyss eye eye": "abyss eye", "terastal fest ": "terastal festival "}
OTHER = re.compile(r"one piece|riftbound|magic the|magic:|\bmtg\b|yu-?gi-?oh|lorcana|topps|panini|gundam|digimon"
                   r"|dragon ball|naruto|star wars|union arena|weiss|flesh and blood|formula 1|\buefa\b|\bnba\b|nintendo switch|kulakl[ıi]k", re.I)


def norm(s):
    s = unicodedata.normalize("NFKD", s.lower().replace("ı", "i"))
    return re.sub(r"\s+", " ", "".join(c for c in s if not unicodedata.combining(c))).strip()


JP_ONLY = re.compile(r"aura seeker|storm emeralda|aby+s|ninja spinner|nihil zero|mega dream|inferno x|mega brave|mega symphonia|"
                     r"glory of team rocket|heat wave arena|battle partner|terastal fest|super electric|paradise dragona|"
                     r"stellar miracle|night wanderer|mask of change|crimson haze|wild force|cyber judge|shiny treasure|"
                     r"future flash|ancient roar|raging surf|black flame|snow hazard|clay burst|triplet beat|vstar universe|paradigm trigger")
CN_ONLY = re.compile(r"gem pack|terastal gathering|blade awakening|chasing glory|brilliant illusions")


def language(n):
    for lang, rx in (("Japonca", r"japon|japan|\bjpn?\b"), ("Korece", r"korean|korece|\bkr\b|\bkor\b"),
                     ("Çince", r"chinese|\bcince\b|\bcn\b|\bchn\b"), ("İtalyanca", r"italyan|italian"),
                     ("Almanca", r"almanca|german\b"), ("Fransızca", r"fransizca|french"),
                     ("İspanyolca", r"ispanyol|spanish")):
        if re.search(rx, n):
            return lang
    return "Çince" if CN_ONLY.search(n) else "Japonca" if JP_ONLY.search(n) else "İngilizce"


def kind(n):
    if re.search(r"\b(psa|bgs|cgc|ace|tag) ?\d+|graded", n):
        return "Graded"
    if re.search(r"\bbinder\b.*(cepli|kapasite|pro-binder)|\bpro[- ]binder|deckbox|kart koruyucu|\b(apex|etb|deck) sleeves\b|acrylic|akrilik|toploader|top loader|playmat|oyun mati|\bkilif|card sleeves?\b|deck box|\bfunko|figur\b|"
                 r"peluş|pelus|plush|magnet|anahtarlik|card binder|\balbum|portfolio(?!.*booster)", n):
        return "Aksesuar"
    if re.search(r"elite trainer|\betb\b", n):
        return "Elite Trainer Box"
    if re.search(r"booster bundle", n):
        return "Booster Bundle"
    if re.search(r"booster (box|display)|booster kutusu", n):
        return "Booster Box"
    if re.search(r"blister", n):
        return "Blister"
    if re.search(r"\btins?\b", n):
        return "Tin"
    if re.search(r"booster|\bpaket|\bpack\b|\bsingle packs\b", n):
        return "Booster Pack"
    if re.search(r"\(series \d\)|\bdisplay$", n):
        return "Koleksiyon kutusu"
    if re.search(r"\{cond:|\^\d+|\d+//\d+|\d/[a-z]+-p\b|\b(sm|swsh|xy|svp?)-? ?\d{2,3}\b|^(?!.*(paket|adet|seri)).{3,30} \d{2,3}( promo)?( \(\w+\))?$", n):
        return "Tekli kart"
    if re.search(r"#\s?\w*\d+|\b[a-z]{0,3}\d{1,4}\s?/\s?[a-z]{0,3}\d{1,4}\b| - \d{1,3} - |\b(art|illustration|secret|double|ultra) rare\b|\bpromos?\b|cosmos holo|prerelease| - s[mv]\w*\d+|\bsvp?-?p?\b.*\d{3}", n):
        return "Tekli kart"
    if re.search(r"\([^)]*\d+\w?\)$", n) or re.search(rf"^[^:]+ - ({'|'.join(SETS)})$", n):
        return "Tekli kart"
    return "Koleksiyon kutusu" if re.search(r"box|collection|koleksiyon|\bset\b|deck|kutu|premium|chest|calendar", n) else "Diğer"


def group(n, typ, lang):
    """Yalnızca güvenle eşleşebilen standart ürünler için anahtar döndürür."""
    if typ not in ("Booster Box", "Elite Trainer Box", "Booster Bundle", "Booster Pack"):
        return None
    if re.search(r"\bpin\b|costco|\b[2-9][- ]?pack\b|half|yarim|\bcase\b|sepeti|mystery|art set|\+|\bve\b.*etb|\b[2-9]'?l[iu]\b|\bx ?\d+\b|\b\d+ ?x\b|jumbo|"
                 r"deluxe|(bundle|pack|blister|etb).*\bdisplay\b|coin set|badge|\d+'?l[iu] paket|loose|hasarli|damaged", n):
        return None
    n = re.sub(r"vol\.? ?(\d+)", r"vol\1.", n)
    if typ == "Booster Pack" and re.search(r"sleeved|\b([2-9]|[1-9]\d) (booster )?(pack|paket)|premium|collection|box|\d'?l[iu]\b", n):
        return None
    # mağazalar aynı sete "30th Anniversary", "30th Anniversary Celebrations" veya "30. Yıl Kutlaması" da diyor
    t = re.sub(r"\b30(?:th|\.? ?yil) (?:(?:anniversary|kutlamasi)(?: celebrations?)?|celebrations)(?=\s)", "30th celebration", n + " ")
    for a, b in ALIASES.items():
        t = t.replace(a, b)
    found = [s for s in SETS if re.search(rf"\b{re.escape(s)}\b", t)]
    if len(found) > 1:  # "Mega Evolution Chaos Rising": seri adını at
        found = [s for s in found if s != "mega evolution"]
    if len(found) != 1:
        return None
    name = found[0]
    if name == "gem pack":
        v = re.search(r"vol(\d+)|gem pack v?(\d+)", t)
        if not v:
            return None
        name += f" vol. {v[1] or v[2]}"
    if name == "mega evolution" and typ == "Elite Trainer Box":
        v = re.search(r"lucario|gardevoir", t)
        if not v:
            return None
        name += " " + v[0]
    extra = ""
    if re.search(r"pokemon center", n):
        extra = " (Pokémon Center)"
    elif "slim" in n:
        extra = " (Slim)"
    title = "151" if name == "151" else " ".join(w.capitalize() if not w[0].isdigit() else w for w in name.split())
    title = title.replace("Pokemon Go", "Pokémon GO").replace(" Of ", " of ").replace("Vstar", "VSTAR")
    return f"{title} {typ}{extra} · {lang}"


def enrich(p):
    n = norm(p["name"])
    p["type"], p["lang"] = kind(n), language(n)
    p["group"] = group(n, p["type"], p["lang"])
    return p


KNOWN = re.compile(r"\b(" + "|".join(re.escape(x) for x in SETS if x not in ("celebrations", "151", "gem pack")) + r")\b")


def known_set(name):
    """Adında "Pokémon" yazmasa da set adından Pokémon ürünü olduğu anlaşılanlar."""
    return bool(KNOWN.search(norm(name)))
