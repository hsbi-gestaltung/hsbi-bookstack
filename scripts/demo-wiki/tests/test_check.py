import io
import unittest
from contextlib import redirect_stdout

from check import expected, parse_csrf, print_table, search_hit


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
        }
        want = {
            "Gast": {"SHK": False, "WHK": False, "Aushilfe": False, "shelf": False, "Veranstaltungen": False},
            "Kim Editor": {"SHK": True, "WHK": True, "Aushilfe": True, "shelf": True, "Veranstaltungen": True},
            "Sam SHK": {"SHK": True, "WHK": False, "Aushilfe": False, "shelf": True, "Veranstaltungen": False},
            "Jo WHK": {"SHK": True, "WHK": True, "Aushilfe": False, "shelf": True, "Veranstaltungen": True},
            "Luca Aushilfe": {"SHK": False, "WHK": False, "Aushilfe": True, "shelf": True, "Veranstaltungen": False},
            "Alex Angestellte": {"SHK": False, "WHK": False, "Aushilfe": False, "shelf": True,
                                 "Veranstaltungen": True},
            "Robin Lehrende": {"SHK": False, "WHK": False, "Aushilfe": False, "shelf": True,
                               "Veranstaltungen": True},
        }
        for actor, roles in actors.items():
            for target, ok in want[actor].items():
                self.assertEqual(expected(roles, target), ok, (actor, target))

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


if __name__ == "__main__":
    unittest.main()
