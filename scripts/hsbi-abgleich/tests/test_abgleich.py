import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from abgleich import Abgleich, tag_values  # noqa: E402
from bsclient import ApiError  # noqa: E402
from fetcher import Fetcher, Robots, extract_main, is_allowed_url  # noqa: E402

ROBOTS = """User-agent: *
Disallow: /intern/
Disallow: /admin

User-agent: *
Crawl-delay: 10
"""
U1 = "https://www.hsbi.de/karriere/hilfskraefte"
PFLEGE = 99


def seite(text):
    return (f"<html><head><title>T</title></head><body><header>Menü</header>"
            f'<div id="wrapper_main"><div id="middle_col"><div id="text"><h1>Hilfskräfte</h1>'
            f"<p>{text}</p><script>x()</script></div></div></div><footer>Fuß</footer></body></html>")


class FakeApi:
    base_url = "http://wiki"

    def __init__(self):
        self.pages = {1: {"id": 1, "name": "Seite A", "book_id": 5,
                          "tags": [{"name": "HSBI-Quelle", "value": U1}]}}
        self.next_id = 100
        self.writes = []

    def get(self, path, params=None):
        if path == "/books":
            return {"data": [{"id": PFLEGE, "name": "Wiki-Pflege"}]}
        pid = int(path.rsplit("/", 1)[1])
        if pid not in self.pages:
            raise ApiError("nicht gefunden", 404)
        return self.pages[pid]

    def search_pages(self, query):
        return list(self.pages.values())

    def post(self, path, data):
        self.writes.append(("POST", data))
        pid, self.next_id = self.next_id, self.next_id + 1
        self.pages[pid] = {"id": pid, "book_id": data["book_id"], **data}
        return self.pages[pid]

    def put(self, path, data):
        self.writes.append(("PUT", data))
        pid = int(path.rsplit("/", 1)[1])
        if pid not in self.pages:
            raise ApiError("nicht gefunden", 404)
        self.pages[pid].update(data)
        return self.pages[pid]

    def reviews(self):
        return [p for p in self.pages.values() if p["book_id"] == PFLEGE]


class FakeWeb:
    def __init__(self):
        self.urls = {"https://www.hsbi.de/robots.txt": (200, {}, ROBOTS.encode())}
        self.calls = []

    def html(self, url, text):
        self.urls[url] = (200, {"content-type": "text/html; charset=UTF-8"}, seite(text).encode())

    def __call__(self, url, headers):
        self.calls.append((url, headers))
        r = self.urls.get(url)
        if isinstance(r, Exception):
            raise r
        return r or (404, {}, b"")


class Basis(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.state = Path(self.tmp.name) / "state.json"
        self.api = FakeApi()
        self.web = FakeWeb()
        self.sleeps = []
        self.logs = []
        self.web.html(U1, "Alt: 10 Stunden")

    def tearDown(self):
        self.tmp.cleanup()

    def lauf(self, dry=False):
        f = Fetcher(opener=self.web, sleep=self.sleeps.append, clock=lambda: 0.0)
        Abgleich(self.api, f, self.state, dry_run=dry, logger=self.logs.append).run_once()

    def status_setzen(self, wert):
        r = self.api.reviews()[0]
        r["tags"] = [{"name": "HSBI-Quelle", "value": U1}, {"name": "Status", "value": wert}]


class Tests(Basis):
    def test_erster_lauf_nur_baseline(self):
        self.lauf()
        self.assertEqual(self.api.writes, [])
        self.assertTrue(self.state.exists())

    def test_unveraendert(self):
        self.lauf()
        self.lauf()
        self.assertEqual(self.api.writes, [])

    def test_geaendert_legt_pruefseite_an(self):
        self.lauf()
        self.web.html(U1, "Neu: 12 Stunden")
        self.lauf()
        (r,) = self.api.reviews()
        self.assertEqual(r["name"], "HSBI-Änderung: Hilfskräfte")
        self.assertEqual(tag_values(r, "Status"), ["offen"])
        self.assertEqual(tag_values(r, "HSBI-Quelle"), [U1])
        self.assertIn("-Alt: 10 Stunden", r["html"])
        self.assertIn("+Neu: 12 Stunden", r["html"])
        self.assertIn("/link/1", r["html"])
        # zweiter Lauf ohne neue Änderung: keine weiteren Schreibzugriffe
        n = len(self.api.writes)
        self.lauf()
        self.assertEqual(len(self.api.writes), n)

    def test_erneut_geaendert_waehrend_offen(self):
        self.lauf()
        self.web.html(U1, "Neu: 12 Stunden")
        self.lauf()
        self.web.html(U1, "Noch neuer: 14 Stunden")
        self.lauf()
        (r,) = self.api.reviews()
        self.assertEqual([w[0] for w in self.api.writes], ["POST", "PUT"])
        self.assertIn("-Alt: 10 Stunden", r["html"])   # Vergleich bleibt zur geprüften Fassung
        self.assertIn("+Noch neuer: 14 Stunden", r["html"])

    def test_erledigt_uebernimmt_baseline(self):
        self.lauf()
        self.web.html(U1, "Neu: 12 Stunden")
        self.lauf()
        self.status_setzen("erledigt")
        self.lauf()
        n = len(self.api.writes)
        self.lauf()
        self.assertEqual(len(self.api.writes), n)       # kein Alarm mehr
        # nächste Änderung: gleiche Seite wird wieder auf offen gesetzt
        self.web.html(U1, "Dritte Fassung")
        self.lauf()
        (r,) = self.api.reviews()
        self.assertEqual(tag_values(r, "Status"), ["offen"])
        self.assertIn("-Neu: 12 Stunden", r["html"])

    def test_erledigte_pruefseite_geloescht_neue_aenderung(self):
        self.lauf()
        self.web.html(U1, "Neu: 12 Stunden")
        self.lauf()
        self.status_setzen("erledigt")
        self.lauf()
        # Editor löscht die erledigte Prüfseite (Papierkorb: API liefert 404)
        rid = self.api.reviews()[0]["id"]
        del self.api.pages[rid]
        self.web.html(U1, "Dritte Fassung")
        self.lauf()
        (r,) = self.api.reviews()
        self.assertNotEqual(r["id"], rid)
        self.assertEqual(tag_values(r, "Status"), ["offen"])
        self.assertIn("+Dritte Fassung", r["html"])

    def test_robots_disallow(self):
        self.api.pages[1]["tags"] = [{"name": "HSBI-Quelle", "value": "https://www.hsbi.de/intern/x"}]
        self.web.html("https://www.hsbi.de/intern/x", "geheim")
        self.lauf()
        self.assertNotIn("https://www.hsbi.de/intern/x", [c[0] for c in self.web.calls])
        self.assertTrue(any("robots.txt" in m and "WARNUNG" in m for m in self.logs))

    def test_fremder_host_uebersprungen(self):
        self.api.pages[1]["tags"] = [{"name": "HSBI-Quelle", "value": "https://example.org/x"}]
        self.lauf()
        self.assertEqual([c[0] for c in self.web.calls], [])
        self.assertTrue(any("WARNUNG" in m for m in self.logs))
        self.assertFalse(is_allowed_url("http://www.hsbi.de/x"))
        self.assertFalse(is_allowed_url("https://www.hsbi.de.evil.org/x"))

    def test_pdf_hash_ohne_diff(self):
        u = "https://www.hsbi.de/media/richtlinie.pdf"
        self.api.pages[1]["tags"] = [{"name": "HSBI-Quelle", "value": u}]
        self.web.urls[u] = (200, {"content-type": "application/pdf"}, b"%PDF-1")
        self.lauf()
        self.web.urls[u] = (200, {"content-type": "application/pdf"}, b"%PDF-2")
        self.lauf()
        (r,) = self.api.reviews()
        self.assertIn("PDF", r["html"])
        self.assertIn("nicht möglich", r["html"])

    def test_netzwerkfehler_keine_pruefseite(self):
        self.lauf()
        self.web.urls[U1] = urllib.error.URLError("down")
        self.lauf()
        self.assertEqual(self.api.writes, [])
        self.assertTrue(any("FEHLER" in m for m in self.logs))
        self.web.urls[U1] = (503, {}, b"")
        self.lauf()
        self.assertEqual(self.api.writes, [])

    def test_trockenlauf_schreibt_nichts(self):
        self.lauf()
        self.web.html(U1, "Neu")
        self.lauf(dry=True)
        self.assertEqual(self.api.writes, [])
        self.lauf()   # echter Lauf danach meldet noch
        self.assertEqual(len(self.api.reviews()), 1)

    def test_crawl_delay_wird_eingehalten(self):
        t = [0.0]
        f = Fetcher(opener=self.web, sleep=lambda s: t.__setitem__(0, t[0] + s), clock=lambda: t[0])
        f.fetch(U1)
        self.assertGreaterEqual(t[0], 10)


class Unit(unittest.TestCase):
    def test_robots_gruppen_zusammengefuehrt(self):
        r = Robots(ROBOTS)
        self.assertEqual(r.delay, 10)
        self.assertFalse(r.allowed("https://www.hsbi.de/intern/a"))
        self.assertFalse(r.allowed("https://www.hsbi.de/admin.php"))
        self.assertTrue(r.allowed("https://www.hsbi.de/karriere"))

    def test_extraktion_ohne_nav_footer_skripte(self):
        text, titel = extract_main(seite("Hallo <b>Welt</b>"))
        self.assertEqual(text, "Hilfskräfte\nHallo Welt")
        self.assertEqual(titel, "Hilfskräfte")
        self.assertNotIn("Menü", text)
        self.assertNotIn("x()", text)


if __name__ == "__main__":
    unittest.main()
