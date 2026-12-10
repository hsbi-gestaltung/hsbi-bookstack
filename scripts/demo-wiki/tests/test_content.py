import re
import unittest

import content as C

SHELF_NAMES = [
    "Kommunikationsdesign (KD)",
    "Fotografie & Bildmedien (FuB)",
    "Digital Media & Experiment (DMX)",
    "Mode (M)",
    C.ATKP_SHELF,
    "Werkstätten",
    "Gremien",
    "Personalangelegenheiten",
    "Organisation",
    "Zugangsdaten",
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
        self.assertEqual([b.name for b in org.books], ["Veranstaltungen (Beispiel)", "Wiki-Pflege"])
        zd_shelf = shelf("Zugangsdaten")
        self.assertTrue(zd_shelf.internal)
        self.assertEqual([b.name for b in zd_shelf.books], ["Zugangsdaten"])
        pers = shelf("Personalangelegenheiten")
        self.assertTrue(pers.internal)
        self.assertEqual([b.name for b in pers.books], ["SHK", "WHK", "Aushilfen"])
        self.assertEqual({b.name: b.internal for b in org.books + pers.books + zd_shelf.books},
                         {"SHK": "SHK", "WHK": "WHK", "Aushilfen": "Aushilfe",
                          "Veranstaltungen (Beispiel)": "Veranstaltungen", "Wiki-Pflege": "Wiki-Pflege",
                          "Zugangsdaten": "Zugangsdaten"})
        self.assertEqual([c.name for c in book("SHK").chapters],
                         ["Einarbeitung", "Arbeitszeiterfassung", "Übergabe", "Abläufe", "Zugänge",
                          "Team Öffentlichkeitsarbeit"])
        self.assertEqual([c.name for c in book("WHK").chapters],
                         ["Einarbeitung", "Arbeitszeiterfassung", "Übergabe", "Abläufe", "Zugänge"])
        self.assertEqual([c.name for c in book("Aushilfen").chapters],
                         ["Einstieg", "Ablauf eines Einsatzes", "Abrechnung", "Bildrechte und Abgabe der Fotos"])
        for s in C.SHELVES:
            if s.name not in ("Organisation", "Personalangelegenheiten", "Zugangsdaten"):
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
                         {"SHK", "WHK", "Aushilfe", "Angestellte", "Lehrende", C.WATCHER, "Zugangsdaten"})
        by = {r["display_name"]: r for r in C.ROLES}
        self.assertEqual(by[C.WATCHER]["permissions"], ["access-api"])
        self.assertEqual(by["Zugangsdaten"]["permissions"], [])  # insbesondere kein content-export
        perms = {r["display_name"]: sorted(r["permissions"]) for r in C.ROLES}
        self.assertNotIn("content-export", sum(perms.values(), []))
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
            "Mika Zugangsdaten": ("Viewer", "Zugangsdaten"),
            "Dienstkonto HSBI-Abgleich (Demo)": ("Viewer", C.WATCHER),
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
            if s.name == "Zugangsdaten":
                continue  # Zugangsdaten-Buch: eigener Test mit erfundenen Beispielwerten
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
                    self.assertEqual(p.example, b.name != "Wiki-Pflege", p.name)


    # -- Fachgruppe ----------------------------------------------------
    def test_atkp_shelf(self):
        s = shelf(C.ATKP_SHELF)
        self.assertEqual(C.ATKP_SHELF, "Ästh. Theorie und künstl. Praxis")
        self.assertFalse(s.internal)
        self.assertEqual(C.SHELVES.index(s), 4)  # direkt nach den vier Studienrichtungen
        self.assertIn(C.ATKP_FULL, s.description_html)
        self.assertIn("https://www.hsbi.de/gestaltung/theorie-kuenstlerische-praxis/inhalte", s.description_html)
        self.assertEqual([b.name for b in s.books],
                         ["Ästhetische Theorie", "Künstlerische Praxis", "Kuratorische Praxis"])
        for b in s.books:
            self.assertIsNone(b.internal)
            self.assertIn("Beispiel", b.description_html)
            pages = list(all_pages(b))
            self.assertTrue(1 <= len(pages) <= 2, b.name)
            for p_ in pages:
                self.assertIn({"name": "Galerie", "value": "aus"}, p_.tags)
                self.assertIn("Beispielinhalt", p_.html)

    # -- HSBI-Quellen ---------------------------------------------------
    def test_hsbi_quelle_tags_match_links(self):
        found = 0
        for b in [book("SHK"), book("WHK")]:
            for p_ in all_pages(b):
                urls = re.findall(r'href="(https://www\.hsbi\.de[^"]*)"', p_.html)
                tags = [t["value"] for t in p_.tags if t["name"] == "HSBI-Quelle"]
                if "{{include:" in p_.html:  # Link kommt per Einbettung, Schlagwort steht trotzdem auf der Seite
                    self.assertTrue(set(urls) <= set(tags), p_.name)
                else:
                    self.assertEqual(sorted(set(urls)), sorted(tags), p_.name)
                self.assertEqual(len(tags), len(set(tags)))
                found += bool(tags)
        self.assertGreaterEqual(found, 6)
        for b in (book("SHK"), book("WHK")):
            info = page(b, "Infos der HSBI")
            self.assertEqual({t["value"] for t in info.tags if t["name"] == "HSBI-Quelle"}, set(C.HSBI_URLS))
            self.assertNotRegex(info.html, r"\d+\s*(€|Euro)")  # keine Stundensätze kopieren

    def test_aushilfen_no_hsbi_tags(self):
        for p_ in all_pages(book("Aushilfen")):
            self.assertFalse([t for t in p_.tags if t["name"] == "HSBI-Quelle"])

    # -- Wiki-Pflege ----------------------------------------------------
    def test_wiki_pflege_book(self):
        b = book("Wiki-Pflege")
        self.assertIn(b, shelf("Organisation").books)
        self.assertEqual([p_.name for p_ in all_pages(b)], ["So funktioniert der HSBI-Abgleich"])
        self.assertIn("Status=erledigt", b.description_html)
        self.assertIn("Prüfaufträge", b.description_html)

    # -- Zugangsdaten ---------------------------------------------------
    def test_zugangsdaten_book(self):
        b = book("Zugangsdaten")
        self.assertIn(b, shelf("Zugangsdaten").books)
        self.assertNotIn(b, shelf("Organisation").books)
        pages = list(all_pages(b))
        self.assertGreaterEqual(len(pages), 3)
        for p_ in pages:
            self.assertIn({"name": "Galerie", "value": "aus"}, p_.tags)
            self.assertIn({"name": "Checkliste", "value": "aus"}, p_.tags)
        text = " ".join(p_.html for p_ in pages)
        self.assertIn("beispiel-passwort-123", text)
        self.assertIn("Instagram @hsbi_gestaltung_beispiel", [p_.name for p_ in pages])
        for needle in ("2FA", "Versionsverlauf", "Revisionen", "Screenshots", "Rolle Zugangsdaten"):
            self.assertIn(needle, text)
        self.assertIn("callout", text)
        # einziges Passwort ist der erfundene Beispielwert
        self.assertEqual(set(re.findall(r"Passwort</td><td>([^<]+)", text)), {"beispiel-passwort-123"})

    def test_no_passwords_pointer(self):
        self.assertIn("Zugangsdaten", C.NO_PASSWORDS)
        self.assertIn("nirgendwo sonst", C.NO_PASSWORDS)
        self.assertNotIn("Passwortmanager", C.NO_PASSWORDS)
        for b, ch in (("SHK", "Zugänge"), ("WHK", "Zugänge")):
            self.assertIn(C.NO_PASSWORDS, " ".join(p_.html for p_ in chapter(book(b), ch).pages))
        self.assertIn(C.NO_PASSWORDS, page(book("SHK"), "Zugänge Social Media").html)

    def test_organisation_not_mentioned_in_moved_books(self):
        for n in ("SHK", "WHK", "Aushilfen"):
            self.assertNotIn("Organisation", book(n).description_html)


if __name__ == "__main__":
    unittest.main()
