import re
import unittest

import content as C

SHELF_NAMES = [
    "Kommunikationsdesign (KD)",
    "Fotografie & Bildmedien (FuB)",
    "Digital Media & Experiment (DMX)",
    "Mode (M)",
    "Werkstätten",
    "Gremien",
    "Organisation",
]
WERKSTAETTEN = [
    "Analoge Druckwerkstatt", "Animation Lab", "Bildbearbeitung (ehemals Scanstraße)",
    "Buchbindewerkstatt", "Computer Labs", "Digitale Druckwerkstatt", "Expanded Cinema",
    "Fotografielabore", "Fotografiewerkstätten", "Handsatzwerkstatt", "Institut für Buchgestaltung",
    "Interaction Design Lab", "Nähwerkstätten", "Objektwerkstatt", "Rahmenlager",
    "Siebdruckwerkstatt Grafik", "Siebdruckwerkstatt Mode", "Stricklabor", "Video/Audio Lab", "Zeichensaal",
]
GREMIEN = ["Fachbereichsrat", "Fachschaftsrat", "Studienbeirat", "Prüfungsausschuss",
           "QV-Kommission", "Raumausschuss", "Beauftragte"]
FULL = ["Objektwerkstatt", "Fotografiewerkstätten", "Nähwerkstätten"]


def shelf(name):
    return next(s for s in C.SHELVES if s.name == name)


def book(name):
    return next(b for s in C.SHELVES for b in s.books if b.name == name)


def all_pages(b):
    yield from b.pages
    for ch in b.chapters:
        yield from ch.pages


def chapter(b, name):
    return next(c for c in b.chapters if c.name == name)


def page(b, name):
    return next(p for p in all_pages(b) if p.name == name)


class ContentTests(unittest.TestCase):
    def test_shelf_names_exact(self):
        self.assertEqual([s.name for s in C.SHELVES], SHELF_NAMES)

    def test_werkstaetten_20_books(self):
        self.assertEqual([b.name for b in shelf("Werkstätten").books], WERKSTAETTEN)

    def test_gremien_7_books(self):
        g = shelf("Gremien")
        self.assertEqual([b.name for b in g.books], GREMIEN)
        for b in g.books:
            names = [p.name for p in all_pages(b)]
            self.assertFalse(any("Protokoll" in n for n in names), b.name)
            if b.name == "Beauftragte":
                self.assertTrue(2 <= len(names) <= 3, names)
            else:
                self.assertEqual(sorted(names), sorted(["Aufgaben", "Zusammensetzung", "Sitzungstermine"]))

    def test_studienrichtung_example_books(self):
        for s in C.SHELVES[:4]:
            self.assertTrue(2 <= len(s.books) <= 3, s.name)
            for b in s.books:
                self.assertTrue(2 <= len(list(all_pages(b))) <= 4, b.name)

    def test_studienrichtung_links(self):
        self.assertEqual(set(shelf("Mode (M)").links_to),
                         {"Nähwerkstätten", "Stricklabor", "Siebdruckwerkstatt Mode", "Objektwerkstatt"})
        for s in C.SHELVES[:4]:
            self.assertTrue(s.links_to, s.name)
            for n in s.links_to:
                self.assertIn(n, WERKSTAETTEN)

    def test_book_names_unique(self):
        names = [b.name for s in C.SHELVES for b in s.books]
        self.assertEqual(len(names), len(set(names)))
        self.assertIn("Abschlussarbeiten Mode", names)

    def test_studienrichtung_full_names_in_text(self):
        self.assertIn("Kommunikationsdesign", shelf("Kommunikationsdesign (KD)").description_html)
        self.assertIn("Mode", shelf("Mode (M)").description_html)

    def test_no_werkstatt_in_studienrichtung_shelves(self):
        for s in C.SHELVES[:4]:
            for b in s.books:
                self.assertNotIn(b.name, WERKSTAETTEN)

    def test_internal_books(self):
        org = shelf("Organisation")
        self.assertTrue(org.internal)
        self.assertEqual([b.name for b in org.books], ["SHK", "WHK", "Aushilfen", "Veranstaltungen (Beispiel)"])
        self.assertEqual({b.name: b.internal for b in org.books},
                         {"SHK": "SHK", "WHK": "WHK", "Aushilfen": "Aushilfe",
                          "Veranstaltungen (Beispiel)": "Veranstaltungen"})
        self.assertEqual([c.name for c in book("SHK").chapters],
                         ["Einarbeitung", "Arbeitszeiterfassung", "Übergabe", "Abläufe", "Zugänge",
                          "Team Öffentlichkeitsarbeit"])
        self.assertEqual([c.name for c in book("WHK").chapters],
                         ["Einarbeitung", "Arbeitszeiterfassung", "Übergabe", "Abläufe", "Zugänge"])
        self.assertEqual([c.name for c in book("Aushilfen").chapters],
                         ["Einstieg", "Ablauf eines Einsatzes", "Abrechnung", "Bildrechte und Abgabe der Fotos"])
        for s in C.SHELVES:
            if s.name != "Organisation":
                self.assertFalse(s.internal)
                for b in s.books:
                    self.assertIsNone(b.internal)

    def test_orga_callouts(self):
        for bname in ("SHK", "WHK"):
            b = book(bname)
            az = " ".join(p.html for p in chapter(b, "Arbeitszeiterfassung").pages)
            zu = " ".join(p.html for p in chapter(b, "Zugänge").pages)
            if bname == "SHK":
                self.assertIn("callout", az)
                self.assertIn("personenbezogen", az)
            self.assertIn("callout", zu)
            self.assertIn("Passw", zu)

    def test_internal_page_has_attachment(self):
        p = page(book("SHK"), "Erste Woche")
        self.assertEqual(p.media, ["orga-checkliste-pdf"])

    def test_roles_exact(self):
        self.assertEqual({r["display_name"] for r in C.ROLES},
                         {"SHK", "WHK", "Aushilfe", "Angestellte", "Lehrende"})
        perms = {r["display_name"]: sorted(r["permissions"]) for r in C.ROLES}
        for n in ("SHK", "WHK", "Aushilfe"):
            self.assertEqual(perms[n], ["comment-create-all"])
        for n in ("Angestellte", "Lehrende"):
            self.assertEqual(perms[n], ["comment-create-all", "templates-manage"])
        for r in C.ROLES:
            self.assertIn("Admin", r["description"])

    def test_users_beispiel_test(self):
        self.assertEqual({u["name"]: tuple(u["roles"]) for u in C.USERS}, {
            "Kim Editor": ("Editor",),
            "Sam SHK": ("Viewer", "SHK"),
            "Jo WHK": ("Viewer", "WHK"),
            "Luca Aushilfe": ("Viewer", "Aushilfe"),
            "Alex Angestellte": ("Viewer", "Angestellte"),
            "Robin Lehrende": ("Viewer", "Lehrende"),
        })
        for u in C.USERS:
            self.assertTrue(u["email"].endswith("@beispiel.test"))

    def test_veranstaltungen_book(self):
        org = shelf("Organisation")
        b = book("Veranstaltungen (Beispiel)")
        self.assertIn(b, org.books)
        names = [p.name for p in all_pages(b)]
        self.assertEqual(names, ["Infotag – Vorlage (Beispiel)", "Infotag 14.03.2027 (Beispiel)"])
        for pg_ in all_pages(b):
            self.assertEqual(pg_.html.count('class="task-list-item"'), 6)
            self.assertNotIn("checked", pg_.html)
            self.assertIn("Beispiel", pg_.html)
        texts = re.findall(r'<input[^>]*>([^<]+)', next(all_pages(b)).html)
        self.assertEqual(len(texts), len(set(texts)) + 1)  # genau ein Duplikat (Raum aufschließen)
        self.assertIn("<ul><li class=\"task-list-item\"><input type=\"checkbox\" disabled=\"disabled\">",
                      next(all_pages(b)).html)

    def test_no_secrets_in_content(self):
        for s in C.SHELVES:
            texts = [s.description_html] + [b.description_html for b in s.books]
            texts += [p.html for b in s.books for p in all_pages(b)]
            for t in texts:
                self.assertIsNone(re.search(r"(passwort|password)\s*[:=]\s*\S", t, re.I), t[:80])
                self.assertNotIn("@hsbi.de", t)

    def test_include_keys_resolve(self):
        keys = {}
        order = []
        for s in C.SHELVES:
            for b in s.books:
                if b.name not in order:
                    order.append(b.name)
                for p in all_pages(b):
                    if p.key:
                        keys[p.key] = b.name
        for s in C.SHELVES:
            for b in s.books:
                for p in all_pages(b):
                    for k in re.findall(r"\{\{include:([\w-]+)\}\}", p.html):
                        self.assertIn(k, keys)
                        self.assertLessEqual(order.index(keys[k]), order.index(b.name))

    def test_whk_embeds_arbeitszeit(self):
        html = " ".join(p.html for p in chapter(book("WHK"), "Arbeitszeiterfassung").pages)
        self.assertIn("{{include:arbeitszeit}}", html)

    def test_full_werkstaetten(self):
        for n in FULL:
            b = book(n)
            geraete = chapter(b, "Geräte")
            self.assertTrue(2 <= len(geraete.pages) <= 4, n)
            sich = chapter(b, "Sicherheit")
            key = sich.pages[0].key
            self.assertTrue(key and key.startswith("sicherheit-"))
            for p in geraete.pages:
                self.assertTrue(p.media, p.name)
                self.assertIn("{{include:%s}}" % key, p.html)

    def test_all_werkstaetten_have_hours_page(self):
        for b in shelf("Werkstätten").books:
            p = page(b, "Öffnungszeiten & Ansprechpartner")
            self.assertIn({"name": "Galerie", "value": "aus"}, p.tags)

    def test_werkstatt_tags(self):
        for b in shelf("Werkstätten").books:
            names = {t["name"]: t["value"] for t in b.tags}
            self.assertEqual(names.get("Werkstatt"), b.name)
            self.assertIn("Raum", names)

    def test_external_links(self):
        for b in shelf("Werkstätten").books:
            self.assertIn(f'https://www.hsbi.de/gestaltung/werkstaetten/{C.WERKSTATT_SLUGS[b.name]}"',
                          b.description_html)
        self.assertIn("https://www.hsbi.de/dvz", book("Computer Labs").description_html)
        for b in shelf("Gremien").books:
            self.assertIn(f'https://www.hsbi.de/gestaltung/{C.GREMIEN_SLUGS[b.name]}"', b.description_html)
        self.assertEqual(C.WERKSTATT_SLUGS["Bildbearbeitung (ehemals Scanstraße)"], "scanstrasse")
        self.assertEqual(C.GREMIEN_SLUGS["Prüfungsausschuss"], "pruefungsausschuss")

    def test_all_pages_example(self):
        for s in C.SHELVES:
            for b in s.books:
                for p in all_pages(b):
                    self.assertTrue(p.example)


if __name__ == "__main__":
    unittest.main()
