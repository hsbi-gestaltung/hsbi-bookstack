import io
import tempfile
import unittest
from pathlib import Path
from contextlib import redirect_stdout

from build import State, build
from check import (ACCESS, SEARCH_MARKER, _structural_rows, _targets, expected, parse_csrf,
                   print_table, search_hit)
from content import ATKP_SHELF, SHELVES, USERS, WATCHER
from permissions import ensure_roles, internal_permissions, protector
from tests.fake_api import FakeApi


class CheckTests(unittest.TestCase):
    def test_parse_csrf(self):
        html = '<form><input type="hidden" name="_token" value="abc123XYZ"><input name="email"></form>'
        self.assertEqual(parse_csrf(html), "abc123XYZ")

    def test_parse_csrf_meta(self):
        self.assertEqual(parse_csrf('<meta name="token" content="t0k">'), "t0k")

    def test_expectations_matrix(self):
        actors = {
            "Gast": [],
            "Kim Editor": ["Editor"],
            "Sam SHK": ["Viewer", "SHK"],
            "Jo WHK": ["Viewer", "WHK"],
            "Luca Aushilfe": ["Viewer", "Aushilfe"],
            "Alex Angestellte": ["Viewer", "Angestellte"],
            "Robin Lehrende": ["Viewer", "Lehrende"],
            "Mika Zugangsdaten": ["Viewer", "Zugangsdaten"],
            "Abgleich": ["Viewer", WATCHER],
            "Nur Viewer": ["Viewer"],
        }
        want = {
            "Gast": {},
            "Nur Viewer": {},
            "Kim Editor": {"SHK": 1, "WHK": 1, "Aushilfe": 1, "Veranstaltungen": 1, "Wiki-Pflege": 1,
                           "shelf:Personalangelegenheiten": 1, "shelf:Organisation": 1},
            "Sam SHK": {"SHK": 1, "shelf:Personalangelegenheiten": 1},
            "Jo WHK": {"SHK": 1, "WHK": 1, "Veranstaltungen": 1, "shelf:Personalangelegenheiten": 1,
                       "shelf:Organisation": 1},
            "Luca Aushilfe": {"Aushilfe": 1, "shelf:Personalangelegenheiten": 1},
            "Alex Angestellte": {"Veranstaltungen": 1, "shelf:Organisation": 1},
            "Robin Lehrende": {"Veranstaltungen": 1, "shelf:Organisation": 1},
            "Mika Zugangsdaten": {"Zugangsdaten": 1, "shelf:Zugangsdaten": 1},
            "Abgleich": {"SHK": 1, "WHK": 1, "Aushilfe": 1, "Wiki-Pflege": 1, "shelf:Personalangelegenheiten": 1},
        }
        targets = set(ACCESS)
        for actor, roles in actors.items():
            for target in targets:
                self.assertEqual(expected(roles, target), bool(want[actor].get(target)), (actor, target))
        # Zugangsdaten: nur Mika (und Admin), niemand sonst
        for actor, roles in actors.items():
            self.assertEqual(expected(roles, "Zugangsdaten"), actor == "Mika Zugangsdaten", actor)
        self.assertTrue(expected([], "public"))

    def test_search_hit_ignores_echoed_term(self):
        html = ('<title>Nach Lehrunterstützung suchen</title><input name="term" value="Lehrunterstützung">'
                '<a href="http://w/books/abschlussarbeiten-mode/page/x">Andere</a>')
        self.assertFalse(search_hit(html, "whk"))

    def test_search_hit_finds_result_link(self):
        html = '<a href="http://w/books/whk/page/lehrunterstutzung" class="entity-list-item-link">L</a>'
        self.assertTrue(search_hit(html, "whk"))
        self.assertFalse(search_hit(html, "wh"))

    def test_print_table_detects_mismatch(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            ok = print_table([("Gast", "Buch SHK", False, False), ("Sam SHK", "Buch SHK", True, False)])
        self.assertFalse(ok)
        self.assertIn("FEHLER", buf.getvalue())

    def test_print_table_all_ok(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            self.assertTrue(print_table([("Gast", "Buch SHK", False, False)]))


class TargetTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.api = FakeApi()
        self.state = State(Path(self.tmp.name) / "state.json")
        self.roles = ensure_roles(self.api, self.state)
        build(self.api, self.state, SHELVES, structure_only=False, base_url="http://wiki.test",
              protect=protector(self.api, self.roles))

    def tearDown(self):
        self.tmp.cleanup()

    def test_marker_for_every_internal_book(self):
        for s in SHELVES:
            for b in s.books:
                if b.internal:
                    self.assertIn(b.internal, ACCESS)
                    self.assertIn(b.internal, SEARCH_MARKER)
                    names = [p["name"] + p["html"] for p in self.api.tables["pages"].values()
                             if p["book_id"] == self.state.get(f"book:{b.name}")]
                    self.assertTrue(any(SEARCH_MARKER[b.internal] in n for n in names), b.name)

    def test_targets_cover_new_objects(self):
        t = _targets(self.api, self.state)
        keys = {(k, label) for k, label, _ in t}
        self.assertIn(("Zugangsdaten", "Buch Zugangsdaten"), keys)
        self.assertIn(("Zugangsdaten", "Seite in Zugangsdaten"), keys)
        self.assertIn(("Zugangsdaten", "Suche „Instagram“"), keys)
        self.assertIn(("Wiki-Pflege", "Buch Wiki-Pflege"), keys)
        self.assertIn(("shelf:Personalangelegenheiten", "Regal Personalangelegenheiten"), keys)
        self.assertIn(("shelf:Organisation", "Regal Organisation"), keys)
        self.assertIn(("shelf:Zugangsdaten", "Regal Zugangsdaten"), keys)
        self.assertIn(("public", f"Regal {ATKP_SHELF} (öffentlich)"), keys)

    def test_every_actor_but_mika_is_locked_out_of_zugangsdaten(self):
        locked = [u["name"] for u in USERS if not expected(u["roles"], "Zugangsdaten")]
        self.assertEqual(set(locked), {u["name"] for u in USERS} - {"Mika Zugangsdaten"})
        self.assertIn("Dienstkonto HSBI-Abgleich (Demo)", locked)
        self.assertFalse(expected([], "Zugangsdaten"))

    def test_structural_converter_locked_out(self):
        rows = _structural_rows(self.api, self.state)
        self.assertEqual(rows, [("Dienstkonto Video-Konverter", "Buch Zugangsdaten (Rechte)", False, False)])

    def test_structural_detects_leak(self):
        bid = self.state.get("book:Zugangsdaten")
        pl = internal_permissions("SHK", self.roles)  # enthält den Converter
        self.api.permissions[f"/content-permissions/book/{bid}"] = pl
        self.assertTrue(_structural_rows(self.api, self.state)[0][3])
        # offener Fallback zählt ebenfalls als Leck
        pl2 = internal_permissions("Zugangsdaten", self.roles)
        pl2["fallback_permissions"]["view"] = True
        self.api.permissions[f"/content-permissions/book/{bid}"] = pl2
        self.assertTrue(_structural_rows(self.api, self.state)[0][3])


if __name__ == "__main__":
    unittest.main()
