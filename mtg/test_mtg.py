import unittest
import siniflandir as s


def g(name, price=None):
    return s.enrich({"name": name, "price": price, "stock": True})["group"]


class Test(unittest.TestCase):
    def test_ayni_urun(self):
        key = "Marvel Super Heroes Play Booster Kutusu · İngilizce"
        for n in ("MTG Marvel Super Heroes - Play Booster Box (30 Booster)", "Magic: The Gathering: Marvel Super Heroes Play Booster Display (İngilizce)"):
            self.assertEqual(g(n), key)
        for n in ("Marvel Superheroes Play Booster Pack", "Magic The Gathering TCG Marvel Super Heroes Play Booster Pack"):
            self.assertEqual(g(n), "Marvel Super Heroes Play Booster Paketi · İngilizce")
        self.assertEqual(g("Marvel’s Spiderman Collector Booster Pack"), g("Magic: The Gathering Marvel's Spider-Man Collector Booster Paket"))
        self.assertEqual(g("MAGİC THE GATHERİNG Teenage Mutant Ninja Turtles Bundle"), "Teenage Mutant Ninja Turtles Bundle · İngilizce")

    def test_fiyat_ayirir(self):
        self.assertIn("Kutusu", g("Teenage Mutant Ninja Turtles Play Booster", 11999.99))
        self.assertIn("Paketi", g("The Hobbit Play Booster", 399.99))

    def test_karismasin(self):
        self.assertNotEqual(g("Marvel Super Heroes Bundle"), g("Marvel Super Heroes Gift Bundle"))
        self.assertEqual(g("FINAL FANTASY Commander Deck - FINAL FANTASY X Counter Blitz"), g("Final Fantasy Commander Deck – Counter Blitz"))
        self.assertNotEqual(g("MTG Marvel Super Heroes - Commander Deck (Avengers Assemble)"), g("MTG Marvel Super Heroes - Commander Deck Collector Edition (Avengers Assemble)"))
        self.assertIsNone(g("MTG: Marvel Superheroes Commander Desteleri"))
        self.assertIsNone(g("Final Fantasy Booster Pack"))
        self.assertIsNone(g("MTG Reality Fracture - Bundle {Yırtık Kutu}"))

    def test_elenenler(self):
        for n in ("Anger - 210 - The Lord of the Rings: Tales of Middle-earth Commander Decks", "Magic Broom 45/204 - Into the Inklands",
                  "Magic: The Gathering Lightning Bolt (Marvel Super Heroes Commander #80)", "Magic The Gathering Collector Booster Box Protector Acrylic Case",
                  "Funko Pop Magic the Gathering Jace", "Simagic Alpha Evo Sport GT Direksiyon Seti Bundle", "Jungle Booster Pack - Unlimited",
                  "Ultra Pro Magic: The Gathering Final Fantasy Tonberry Playmat", "Pokemon Booster Bundle", "Terrific Team-Up (Foil) – Marvel's Spider-Man 120", "Orcish Bowmasters (Foil) HOC 019 [EN]"):
            self.assertTrue(s.NotSealed.search(n), n)
        for n in ("The Hobbit Play Booster Pack", "Magic Commander Masters", "MTG Star Trek - Pre-Release Kit", "MTG Secret Lair X - Dune: Balance of Power (Non-Foil Edition)"):
            self.assertFalse(s.NotSealed.search(n), n)

    def test_sonraki_baglantisi(self):
        import crawl
        class C:
            base = "https://x.test"
            late = staticmethod(lambda: False)
            get = staticmethod(lambda u: '<a href="/products/mtg-b">' if "cursor" in u else '<a class="k" href="/products/mtg-a"><a href="/c?direction=next&amp;cursor=1">')
        self.assertEqual(crawl.next_links(C, ["https://x.test/c"], "/products/mtg-"), ["https://x.test/products/mtg-a", "https://x.test/products/mtg-b"])


if __name__ == "__main__":
    unittest.main()
