import copy, json, unittest, urllib.error
from datetime import datetime, timedelta, timezone
from denetle import check
from bildirim import changes, slots
NOW = datetime(2026, 12, 27, 12, tzinfo=timezone.utc)
CFG = {"site": "https://x.test", "en_fazla_saat": 10, "en_az_magaza": 2, "azami_dusus": .4, "ornek_baglanti": 4}
def data(hours=1, n=20, shops=3):
    return {"generated": (NOW - timedelta(hours=hours)).isoformat(), "shops": [{"name": f"M{i}", "status": "ok", "products":
            [{"price": 10, "stock": True, "url": f"https://m{i}.test/{k}"} for k in range(n)]} for i in range(shops)]}
def run(d, before=None, dead=False, down=False):
    def get(u, limit=0):
        if down: raise OSError("kapalı")
        if u == "https://x.test/": return b'<div id="list"></div> data.json'
        if u.endswith("data.json"): return json.dumps(d).encode()
        if dead: raise urllib.error.HTTPError(u, 404, "yok", {}, None)
        return b""
    return check(CFG, get, before, NOW)[0]
class T(unittest.TestCase):
    def test_ok(self): self.assertEqual(run(data(), data()), [])
    def test_down(self): self.assertIn("açılmıyor", run(data(), down=True)[0])
    def test_stale(self): self.assertIn("yenilenmedi", run(data(hours=12))[0])
    def test_drop(self): self.assertEqual(len(run(data(n=10), data(n=20))), 3)
    def test_lost_shop(self):
        d = data(); d["shops"][0]["status"] = "blocked"
        self.assertIn("M0", run(d, data())[0])
    def test_few(self): self.assertIn("Yalnızca 1", run(data(shops=1))[0])
    def test_dead(self): self.assertIn("Açılmayan", run(data(), dead=True)[0])
    def test_renamed_shop(self):
        d = data(); d["shops"][0]["name"] = "Yeni ad"
        self.assertEqual(run(d, data()), [])
    def test_slots(self):
        a, b = slots(datetime(2026, 12, 30, 17, 41, tzinfo=timezone.utc))
        self.assertEqual((a.strftime("%d %H:%M"), b.strftime("%d %H:%M")), ("29 20:30", "30 20:30"))
    def test_changes(self):
        p = lambda u, price, stock, **k: {"url": "https://a.test/" + u, "name": u, "price": price, "stock": stock, "type": "Tin", **k}
        s = lambda n, st, *ps: {"name": n, "status": st, "products": list(ps)}
        a = {"shops": [s("A", "ok", p("1", 100, False), p("2", 100, True), p("3", 100, True)), s("B", "ok")]}
        b = {"shops": [s("A", "ok", p("1", 100, True), p("2", 80, True), p("3", 99, True), p("4", 50, True, first="x")), s("B", "blocked")]}
        shops, stock, down, up, new = changes(a, b)
        self.assertEqual([len(shops), len(stock), len(down), len(up), len(new)], [1, 1, 1, 0, 1])
if __name__ == "__main__": unittest.main()
