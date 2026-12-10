import re
import tempfile
import unittest
from pathlib import Path

import content as C
from build import OwnershipError, State, build
from tests.fake_api import FakeApi

BASE = "http://wiki.test"


def expected_counts(structure_only=False):
    books = chapters = pages = 0
    seen = set()
    for s in C.SHELVES:
        for b in s.books:
            if b.name in seen:
                continue
            seen.add(b.name)
            books += 1
            if structure_only:
                if b.internal:
                    chapters += len(b.chapters)
                continue
            chapters += len(b.chapters)
            pages += len(b.pages) + sum(len(c.pages) for c in b.chapters)
    return books, chapters, pages


class BuildTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.state_path = Path(self.tmp.name) / "state.json"
        self.api = FakeApi(BASE)

    def tearDown(self):
        self.tmp.cleanup()

    def run_build(self, structure_only=False):
        state = State(self.state_path)
        return build(self.api, state, C.SHELVES, structure_only=structure_only, base_url=BASE)

    def test_build_creates_all(self):
        self.run_build()
        books, chapters, pages = expected_counts()
        self.assertEqual(len(self.api.tables["shelves"]), 10)
        self.assertEqual(len(self.api.tables["books"]), books)
        self.assertEqual(len(self.api.tables["chapters"]), chapters)
        self.assertEqual(len(self.api.tables["pages"]), pages)
        werk = self.api.by_name("shelves", "Werkstätten")[0]
        self.assertEqual(len(werk["books"]), 20)

    def test_second_run_creates_nothing(self):
        self.run_build()
        posts = self.api.count("POST")
        self.run_build()
        self.assertEqual(self.api.count("POST"), posts)

    def test_resume_after_partial_run(self):
        self.run_build()
        state = State(self.state_path)
        keys = [k for k, _ in state.items()]
        # Hälfte der Objekte samt State-Eintrag entfernen, als wäre der Lauf abgebrochen
        for k in keys[len(keys) // 2:]:
            kind = k.split(":", 1)[0]
            table = {"shelf": "shelves", "book": "books", "chapter": "chapters", "page": "pages"}[kind]
            oid = state.get(k)
            if oid in self.api.tables[table]:
                self.api.delete(f"/{table}/{oid}")
            state.remove(k)
        state.save()
        self.run_build()
        books, chapters, pages = expected_counts()
        self.assertEqual(len(self.api.tables["books"]), books)
        self.assertEqual(len(self.api.tables["pages"]), pages)
        self.assertEqual(len(self.api.tables["shelves"]), 10)

    def test_recreates_when_owned_id_is_gone(self):
        self.run_build()
        old = self.api.by_name("books", "Rahmenlager")[0]["id"]
        self.api.delete(f"/books/{old}")
        self.run_build()
        new = self.api.by_name("books", "Rahmenlager")
        self.assertEqual(len(new), 1)
        self.assertNotEqual(new[0]["id"], old)
        self.assertEqual(State(self.state_path).get("book:Rahmenlager"), new[0]["id"])

    def test_foreign_name_collision_aborts(self):
        self.api.seed("shelves", name="Werkstätten", books=[])
        with self.assertRaises(OwnershipError) as ctx:
            self.run_build()
        self.assertIn("Werkstätten", str(ctx.exception))
        self.assertIsNone(State(self.state_path).get("shelf:Werkstätten"))

    def test_cd_test_untouched(self):
        cd = self.api.seed("books", name="CD-Test", description_html="x")
        self.run_build()
        touched = [p for m, p in self.api.calls if m in ("PUT", "DELETE", "POST") and p.endswith(f"/{cd['id']}")]
        self.assertEqual(touched, [])
        self.assertEqual(self.api.tables["books"][cd["id"]]["description_html"], "x")

    def test_includes_resolved(self):
        self.run_build()
        src = [p for p in self.api.tables["pages"].values() if p["name"] == "Arbeitszeiten erfassen"]
        shk_book = self.api.by_name("books", "SHK")[0]["id"]
        shk_page = next(p for p in src if p["book_id"] == shk_book)
        whk_page = next(p for p in src if p["book_id"] != shk_book)
        self.assertIn("{{@%d}}" % shk_page["id"], whk_page["html"])
        for p in self.api.tables["pages"].values():
            self.assertNotIn("{{include:", p["html"])

    def test_shelf_links(self):
        self.run_build()
        mode = self.api.by_name("shelves", "Mode (M)")[0]
        links = re.findall(r'href="(%s/books/[^"]+)"' % re.escape(BASE), mode["description_html"])
        self.assertEqual(len(links), 4)
        self.assertIn(f"{BASE}/books/objektwerkstatt", links)
        self.assertEqual(len(mode["books"]), 2)
        self.assertLessEqual(len(mode["description_html"]), 2000)

    def test_shelf_description_max_length(self):
        self.run_build()
        for s in self.api.tables["shelves"].values():
            self.assertLessEqual(len(s["description_html"]), 2000, s["name"])

    def test_book_names_unique(self):
        self.run_build()
        names = [b["name"] for b in self.api.tables["books"].values()]
        self.assertEqual(len(names), len(set(names)))

    def test_structure_only_no_pages(self):
        self.run_build(structure_only=True)
        self.assertEqual(self.api.count("POST", "/pages"), 0)
        shk = self.api.by_name("books", "SHK")[0]["id"]
        names = [c["name"] for c in self.api.tables["chapters"].values() if c["book_id"] == shk]
        self.assertIn("Team Öffentlichkeitsarbeit", names)
        obj = self.api.by_name("books", "Objektwerkstatt")[0]["id"]
        self.assertFalse([c for c in self.api.tables["chapters"].values() if c["book_id"] == obj])


    def test_books_move_between_shelves_on_existing_wiki(self):
        """Altbestand: SHK, WHK, Aushilfen lagen im Regal Organisation und wandern ins neue Regal."""
        legacy = [C.Shelf("Organisation", "alt", [C.SHK_BOOK, C.WHK_BOOK, C.AUSHILFEN_BOOK, C.VERANSTALTUNGEN_BOOK],
                          internal=True)]
        state = State(self.state_path)
        build(self.api, state, legacy, structure_only=True, base_url=BASE)
        org = self.api.by_name("shelves", "Organisation")[0]["id"]
        self.assertEqual(len(self.api.tables["shelves"][org]["books"]), 4)
        self.run_build(structure_only=True)
        names = {i: [self.api.tables["books"][b["id"]]["name"] for b in self.api.tables["shelves"][i]["books"]]
                 for i in self.api.tables["shelves"]}
        self.assertEqual(self.api.by_name("shelves", "Organisation")[0]["id"], org)  # gleiches Regal
        self.assertEqual(names[org], ["Veranstaltungen (Beispiel)", "Wiki-Pflege"])
        zd = self.api.by_name("shelves", "Zugangsdaten")[0]["id"]
        self.assertEqual(names[zd], ["Zugangsdaten"])
        pers = self.api.by_name("shelves", "Personalangelegenheiten")[0]["id"]
        self.assertEqual(names[pers], ["SHK", "WHK", "Aushilfen"])
        self.assertEqual(len(self.api.tables["books"]), expected_counts(True)[0])  # nichts doppelt angelegt


if __name__ == "__main__":
    unittest.main()
