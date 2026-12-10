import io
import unittest
from contextlib import redirect_stdout

from checklist_check import item_keys, page_rendered, print_table, revision_clean, summarize, ticked_users

HTML = (
    '<ul class="contains-task-list">'
    '<li class="task-list-item" data-hsbi-chk-key="aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa-0">A</li>'
    '<li class="task-list-item" data-hsbi-chk-key="bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb-0" checked '
    'data-hsbi-chk-user="7">B <span class="hsbi-chk-meta">✓ Jo WHK, 01.01.2027, 10:00</span></li>'
    '<li class="task-list-item">ohne Kennung</li>'
    '</ul>'
)


class SummarizeTests(unittest.TestCase):
    def test_all_ok(self):
        self.assertTrue(summarize([("a", True), ("b", True)]))

    def test_one_failure(self):
        self.assertFalse(summarize([("a", True), ("b", False)]))

    def test_empty_is_not_ok(self):
        self.assertFalse(summarize([]))

    def test_print_table(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            print_table([("whk-hakt-ab", True), ("doppelt", False)])
        out = buf.getvalue().splitlines()
        self.assertIn("Prüfung", out[0])
        self.assertIn("ok", out[0])
        self.assertTrue(out[1].startswith("whk-hakt-ab"))
        self.assertTrue(out[1].rstrip().endswith("ok"))
        self.assertTrue(out[2].rstrip().endswith("FEHLER"))


class ControlTests(unittest.TestCase):
    def test_page_rendered(self):
        self.assertTrue(page_rendered(200, "<h1>T</h1><li class='task-list-item'>", "T"))
        self.assertFalse(page_rendered(200, "", "T"))
        self.assertFalse(page_rendered(404, "T task-list-item", "T"))

    def test_revision_clean(self):
        ok = '<li class="task-list-item">Beamer</li>'
        self.assertTrue(revision_clean(200, ok, "Beamer"))
        self.assertFalse(revision_clean(200, "", "Beamer"))
        self.assertFalse(revision_clean(200, "<p>Beamer</p>", "Beamer"))
        self.assertFalse(revision_clean(200, ok + '<span class="hsbi-chk-meta">x</span>', "Beamer"))
        self.assertFalse(revision_clean(200, ok + ' data-hsbi-chk-key="x"', "Beamer"))
        self.assertFalse(revision_clean(500, ok, "Beamer"))


class ParseTests(unittest.TestCase):
    def test_item_keys_in_document_order(self):
        keys = item_keys(HTML)
        self.assertEqual(keys, ["a" * 40 + "-0", "b" * 40 + "-0"])

    def test_ticked_users(self):
        self.assertEqual(ticked_users(HTML), {"b" * 40 + "-0": "✓ Jo WHK, 01.01.2027, 10:00"})

    def test_ticked_users_nested(self):
        k1, k2 = "a" * 40 + "-0", "b" * 40 + "-0"
        html = (f'<ul><li class="task-list-item" data-hsbi-chk-key="{k1}" data-hsbi-chk-user="1">'
                '<input type="checkbox" disabled checked>A <span class="hsbi-chk-meta">✓ Jo WHK, x</span>'
                f'<ul><li class="task-list-item" data-hsbi-chk-key="{k2}" data-hsbi-chk-user="1">'
                '<input type="checkbox" disabled checked>B <span class="hsbi-chk-meta">✓ Jo WHK, y</span>'
                '</li></ul></li></ul>')
        self.assertEqual(ticked_users(html), {k1: "✓ Jo WHK, x", k2: "✓ Jo WHK, y"})

    def test_no_items(self):
        self.assertEqual(item_keys("<p>x</p>"), [])
        self.assertEqual(ticked_users("<p>x</p>"), {})


if __name__ == "__main__":
    unittest.main()
