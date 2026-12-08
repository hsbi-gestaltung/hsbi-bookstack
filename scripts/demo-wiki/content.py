"""Inhaltsdefinition des Demo-Wikis (reine Daten, keine API-Aufrufe).

Struktur  = Regale, Bücher (Name, Beschreibung, Schlagwörter), Kapitel.
Beispiel  = alle Seiten (Page.example = True) und Medien.
Platzhalter {{include:<key>}} ersetzt build.py durch {{@<seiten-id>}}.
"""
from __future__ import annotations

from dataclasses import dataclass, field

HSBI = "https://www.hsbi.de"
BSP = "<p class=\"callout info\">Beispielinhalt für die Demo. Namen, Räume und Termine sind erfunden.</p>"


@dataclass
class Page:
    name: str
    html: str
    tags: list[dict] = field(default_factory=list)
    example: bool = True
    key: str | None = None
    media: list[str] = field(default_factory=list)


@dataclass
class Chapter:
    name: str
    description_html: str = ""
    pages: list[Page] = field(default_factory=list)


@dataclass
class Book:
    name: str
    description_html: str
    tags: list[dict] = field(default_factory=list)
    chapters: list[Chapter] = field(default_factory=list)
    pages: list[Page] = field(default_factory=list)
    internal: str | None = None


@dataclass
class Shelf:
    name: str
    description_html: str
    books: list[Book]
    internal: bool = False
    links_to: list[str] = field(default_factory=list)


def tag(name: str, value: str) -> dict:
    return {"name": name, "value": value}


def p(*paragraphs: str) -> str:
    return "".join(f"<p>{x}</p>" for x in paragraphs)


def ul(*items: str) -> str:
    return "<ul>" + "".join(f"<li>{i}</li>" for i in items) + "</ul>"


def ol(*items: str) -> str:
    return "<ol>" + "".join(f"<li>{i}</li>" for i in items) + "</ol>"


def link(url: str, text: str) -> str:
    return f'<a href="{url}">{text}</a>'


# ---------------------------------------------------------------------------
# Slugs auf hsbi.de
# ---------------------------------------------------------------------------
WERKSTATT_SLUGS = {
    "Analoge Druckwerkstatt": "analoge-druckwerkstatt",
    "Animation Lab": "animationlab",
    "Bildbearbeitung (ehemals Scanstraße)": "scanstrasse",
    "Buchbindewerkstatt": "buchbindewerkstatt",
    "Computer Labs": "computerlabs",
    "Digitale Druckwerkstatt": "druckwerkstatt",
    "Expanded Cinema": "expandedcinema",
    "Fotografielabore": "fotografielabore",
    "Fotografiewerkstätten": "fotografiewerkstaetten",
    "Handsatzwerkstatt": "handsatzwerkstatt",
    "Institut für Buchgestaltung": "ifb",
    "Interaction Design Lab": "interactiondesignlab",
    "Nähwerkstätten": "naehwerkstatt",
    "Objektwerkstatt": "objektwerkstatt",
    "Rahmenlager": "rahmenlager",
    "Siebdruckwerkstatt Grafik": "siebdruck",
    "Siebdruckwerkstatt Mode": "siebdruck-mode",
    "Stricklabor": "stricklabor",
    "Video/Audio Lab": "videolab",
    "Zeichensaal": "zeichensaal",
}

GREMIEN_SLUGS = {
    "Fachbereichsrat": "fachbereichsrat",
    "Fachschaftsrat": "fachschaftsrat",
    "Studienbeirat": "studienbeirat",
    "Prüfungsausschuss": "pruefungsausschuss",
    "QV-Kommission": "qv-kommission",
    "Raumausschuss": "raumausschuss",
    "Beauftragte": "beauftragte",
}

WERKSTATT_INFO = {
    "Analoge Druckwerkstatt": "Hochdruck, Tiefdruck und Radierung an historischen und modernen Pressen.",
    "Animation Lab": "Arbeitsplätze und Technik für Stop-Motion und 2D/3D-Animation.",
    "Bildbearbeitung (ehemals Scanstraße)": "Farbkalibrierte Arbeitsplätze, Flachbett- und Filmscanner.",
    "Buchbindewerkstatt": "Werkzeuge und Maschinen für Bindungen, Einbände und Prototypen von Büchern.",
    "Computer Labs": "Pool-Räume mit Windows- und Mac-Rechnern, Gestaltungssoftware, Druck und Scan.",
    "Digitale Druckwerkstatt": "Großformat- und Fine-Art-Drucker für Plakate, Fotografie und Proofs.",
    "Expanded Cinema": "Raum für Projektion, Mehrkanal-Installationen und experimentellen Film.",
    "Fotografielabore": "Schwarzweiß- und Farblabor für analoge Filmentwicklung und Abzüge.",
    "Fotografiewerkstätten": "Studios mit Blitz- und Dauerlicht, Kameras und Zubehör zur Ausleihe.",
    "Handsatzwerkstatt": "Bleisatz und Holzlettern für typografische Experimente und Drucksachen.",
    "Institut für Buchgestaltung": "Forschung und Lehre rund um das gestaltete Buch.",
    "Interaction Design Lab": "Physical Computing, Elektronik, Sensorik und Prototyping.",
    "Nähwerkstätten": "Industrie- und Haushaltsnähmaschinen, Overlock und Bügelplätze.",
    "Objektwerkstatt": "Holz, Kunststoff und Metall: Sägen, Lasercutter und 3D-Druck.",
    "Rahmenlager": "Ausleihe von Bilderrahmen und Passepartouts für Ausstellungen.",
    "Siebdruckwerkstatt Grafik": "Siebdruck auf Papier und Plakaten, Belichtung und Druckplätze.",
    "Siebdruckwerkstatt Mode": "Siebdruck auf Textil, Fixierung und Musterdruck.",
    "Stricklabor": "Hand- und Maschinenstricken für Flächen- und Musterentwicklung.",
    "Video/Audio Lab": "Kameras, Ton- und Schnittplätze für Video- und Audioproduktion.",
    "Zeichensaal": "Großer Arbeitsraum für Zeichnen, Modellstudium und Präsentationen.",
}


# ---------------------------------------------------------------------------
# Werkstätten
# ---------------------------------------------------------------------------
def hours_page(name: str) -> Page:
    return Page("Öffnungszeiten & Ansprechpartner", BSP + p(
        f"Die {name} ist während der Vorlesungszeit Montag bis Donnerstag von 9 bis 16 Uhr geöffnet, "
        "freitags bis 13 Uhr. In der vorlesungsfreien Zeit gelten gesonderte Zeiten.",
        "Werkstattleitung: Kim Beispiel, Raum X 0.00 (Beispiel). Während der Öffnungszeiten helfen "
        "studentische Hilfskräfte.",
    ), tags=[tag("Galerie", "aus")])


def device_page(name: str, intro: str, data: dict, safety: str, steps: list[str],
                sicherheit_key: str, media: list[str]) -> Page:
    rows = "".join(f"<tr><td>{k}</td><td>{v}</td></tr>" for k, v in data.items())
    html = (BSP + p(intro)
            + f'<p class="callout warning">{safety}</p>'
            + "<h2>Technische Daten</h2><table><thead><tr><td>Eigenschaft</td><td>Wert</td></tr></thead>"
            + f"<tbody>{rows}</tbody></table>"
            + "<h2>Kurzanleitung</h2>" + ol(*steps)
            + "<h2>Sicherheitsregeln der Werkstatt</h2>"
            + "{{include:%s}}" % sicherheit_key
            + "<h2>Ansprechpartner</h2>" + p("Werkstattleitung, Raum X 0.00 (Beispiel)."))
    return Page(name, html, tags=[tag("Gerät", name)], media=media)


def safety_page(werkstatt: str, key: str, rules: list[str]) -> Page:
    return Page("Sicherheitsregeln", BSP + p(f"Diese Regeln gelten für alle Geräte der {werkstatt}.")
                + ul(*rules), key=key, tags=[tag("Galerie", "aus")])


def full_werkstatt_chapters(name: str) -> list[Chapter]:
    if name == "Objektwerkstatt":
        key = "sicherheit-objektwerkstatt"
        rules = ["Maschinen nur nach Einweisung benutzen.", "Schutzbrille und Gehörschutz tragen.",
                 "Lange Haare zusammenbinden, keine weite Kleidung, kein Schmuck.",
                 "Absaugung vor dem Start einschalten."]
        devices = [
            device_page("Formatkreissäge", "Für gerade Zuschnitte von Platten und Massivholz.",
                        {"Max. Schnitthöhe": "100 mm", "Formatschiebetisch": "2600 mm", "Absaugung": "zentral"},
                        "Schiebestock verwenden, Spaltkeil nie entfernen.",
                        ["Absaugung einschalten.", "Sägeblatthöhe einstellen.", "Anschlag einstellen und schneiden.",
                         "Maschine ausschalten, Sägeblatt auslaufen lassen."],
                        key, ["objekt-fks-1", "objekt-fks-2", "objekt-fks-pdf"]),
            device_page("Bandsäge", "Für Kurven- und Konturschnitte.",
                        {"Schnitthöhe": "300 mm", "Tischgröße": "500 × 500 mm"},
                        "Sägeblattführung bis knapp über das Werkstück absenken.",
                        ["Blattführung einstellen.", "Werkstück gleichmäßig vorschieben.", "Ausschalten."],
                        key, ["objekt-bandsaege-1", "objekt-bandsaege-pdf"]),
            device_page("Lasercutter", "Schneiden und Gravieren von Holz, Pappe und Acryl.",
                        {"Arbeitsfläche": "1000 × 600 mm", "Leistung": "80 W (Beispiel)"},
                        "Nie unbeaufsichtigt laufen lassen. Kein PVC schneiden.",
                        ["Material einlegen.", "Fokus einstellen.", "Auftrag aus der Software senden.",
                         "Absaugung nachlaufen lassen."],
                        key, ["objekt-laser-1", "objekt-laser-2", "objekt-laser-pdf"]),
            device_page("3D-Drucker", "FDM-Drucker für Modelle und Prototypen.",
                        {"Bauraum": "250 × 210 × 210 mm", "Material": "PLA, PETG"},
                        "Druckbett und Düse sind heiß.",
                        ["Filament prüfen.", "Datei per USB-Stick laden.", "Erste Schicht beobachten."],
                        key, ["objekt-3d-1", "objekt-3d-pdf"]),
        ]
    elif name == "Fotografiewerkstätten":
        key = "sicherheit-fotografiewerkstaetten"
        rules = ["Kabel sichern, keine Stolperfallen.", "Stative mit Sandsäcken beschweren.",
                 "Blitzgeneratoren vor dem Umstecken ausschalten."]
        devices = [
            device_page("Blitzanlage", "Studioblitze mit Lichtformern für Porträt und Still Life.",
                        {"Leistung": "2 × 1200 Ws (Beispiel)", "Auslösung": "Funk"},
                        "Nicht in die Blitzröhre schauen; Einstelllicht wird heiß.",
                        ["Generator einschalten.", "Lichtformer anbringen.", "Funkauslöser koppeln."],
                        key, ["foto-blitz-1", "foto-blitz-pdf"]),
            device_page("Großformatkamera", "Fachkamera 4×5 Zoll mit Verstellungen.",
                        {"Format": "4 × 5 Zoll", "Objektive": "90 mm, 150 mm, 210 mm"},
                        "Kassetten nur im Dunkeln laden.",
                        ["Kamera auf Stativ setzen.", "Scharfstellen auf der Mattscheibe.", "Kassette einschieben."],
                        key, ["foto-gf-1", "foto-gf-pdf"]),
            device_page("Hohlkehle", "Weiße Hohlkehle für freigestellte Aufnahmen.",
                        {"Breite": "4 m", "Farbe": "weiß"},
                        "Nur mit Schuhüberziehern betreten.",
                        ["Hohlkehle reinigen.", "Licht aufbauen.", "Nach der Nutzung abdecken."],
                        key, ["foto-hohlkehle-1", "foto-hohlkehle-pdf"]),
        ]
    elif name == "Nähwerkstätten":
        key = "sicherheit-naehwerkstaetten"
        rules = ["Finger weg von der Nadel, Fußpedal nur beim Nähen berühren.",
                 "Nach Gebrauch Maschine ausschalten und Nadel nach unten stellen.",
                 "Bügeleisen immer abstellen, nie liegen lassen."]
        devices = [
            device_page("Industrienähmaschine", "Steppstich-Maschine für schwere Stoffe.",
                        {"Stichart": "Steppstich", "Motor": "Servomotor"},
                        "Motor läuft leise: Maschine vor dem Einfädeln ausschalten.",
                        ["Oberfaden einfädeln.", "Spule einsetzen.", "Probenaht nähen."],
                        key, ["naeh-industrie-1", "naeh-industrie-pdf"]),
            device_page("Overlock", "Versäubern und Nähen dehnbarer Stoffe.",
                        {"Fäden": "3 oder 4", "Differentialtransport": "ja"},
                        "Messer ist scharf: nicht in den Schneidbereich greifen.",
                        ["Fadenspannung prüfen.", "Stoff unter den Fuß legen.", "Gleichmäßig führen."],
                        key, ["naeh-overlock-1", "naeh-overlock-pdf"]),
            device_page("Dampfbügelstation", "Bügeln und Formen von Stoffen.",
                        {"Dampfdruck": "4 bar (Beispiel)", "Tisch": "absaugend"},
                        "Heißer Dampf: Hände nicht unter die Sohle halten.",
                        ["Wassertank füllen.", "Aufheizen lassen.", "Nach Gebrauch abschalten."],
                        key, ["naeh-buegel-1", "naeh-buegel-pdf"]),
        ]
    else:
        return []
    return [
        Chapter("Sicherheit", "<p>Regeln, die für alle Geräte gelten.</p>", [safety_page(name, key, rules)]),
        Chapter("Geräte", "<p>Eine Seite pro Gerät mit Videos und Betriebsanleitung.</p>", devices),
    ]


def werkstatt_book(name: str) -> Book:
    url = f"{HSBI}/gestaltung/werkstaetten/{WERKSTATT_SLUGS[name]}"
    desc = f"<p>{WERKSTATT_INFO[name]}</p><p>Mehr auf der {link(url, 'Seite der Werkstatt auf hsbi.de')}.</p>"
    if name == "Computer Labs":
        desc += f"<p>Zugänge und Konten: {link(HSBI + '/dvz', 'Datenverarbeitungszentrale (DVZ)')}.</p>"
    return Book(name, desc, tags=[tag("Werkstatt", name), tag("Raum", "X 0.00 (Beispiel)")],
                chapters=full_werkstatt_chapters(name), pages=[hours_page(name)])


WERKSTAETTEN = [werkstatt_book(n) for n in WERKSTATT_SLUGS]

# ---------------------------------------------------------------------------
# Studienrichtungen
# ---------------------------------------------------------------------------


def study_books(full: str) -> list[Book]:
    return [
        Book(f"Studienverlauf {full}", f"<p>Orientierung im Studium {full}.</p>", pages=[
            Page("Studienstart", BSP + p(f"Was Erstsemester im Studium {full} in den ersten Wochen erwartet."),
                 tags=[tag("Galerie", "aus")]),
            Page("Module im Überblick", BSP + p("Pflicht- und Wahlmodule je Semester (Beispiel).")
                 + ul("Grundlagen Gestaltung", "Projektmodul", "Theorie"), tags=[tag("Galerie", "aus")]),
            Page("Auslandssemester", BSP + p("Ablauf, Fristen und Ansprechpersonen (Beispiel)."),
                 tags=[tag("Galerie", "aus")]),
        ]),
        Book(f"Abschlussarbeiten {full}", f"<p>Leitfaden für Bachelor- und Masterarbeiten in {full}.</p>", pages=[
            Page("Anmeldung und Fristen", BSP + p("Schritte von der Themenfindung bis zur Anmeldung."),
                 tags=[tag("Galerie", "aus")]),
            Page("Präsentation und Abgabe", BSP + p("Formate, Abgabeort und Termine (Beispiel)."),
                 tags=[tag("Galerie", "aus")]),
        ]),
    ]


STUDIENRICHTUNGEN = [
    ("Kommunikationsdesign (KD)", "Kommunikationsdesign",
     ["Analoge Druckwerkstatt", "Digitale Druckwerkstatt", "Buchbindewerkstatt", "Handsatzwerkstatt",
      "Siebdruckwerkstatt Grafik", "Institut für Buchgestaltung", "Zeichensaal", "Computer Labs"]),
    ("Fotografie & Bildmedien (FuB)", "Fotografie & Bildmedien",
     ["Fotografielabore", "Fotografiewerkstätten", "Bildbearbeitung (ehemals Scanstraße)", "Rahmenlager",
      "Digitale Druckwerkstatt"]),
    ("Digital Media & Experiment (DMX)", "Digital Media & Experiment",
     ["Animation Lab", "Interaction Design Lab", "Expanded Cinema", "Video/Audio Lab", "Computer Labs"]),
    ("Mode (M)", "Mode",
     ["Nähwerkstätten", "Stricklabor", "Siebdruckwerkstatt Mode", "Objektwerkstatt"]),
]

# ---------------------------------------------------------------------------
# Gremien
# ---------------------------------------------------------------------------
GREMIEN_INFO = {
    "Fachbereichsrat": "Entscheidet über zentrale Angelegenheiten des Fachbereichs.",
    "Fachschaftsrat": "Vertretung der Studierenden im Fachbereich.",
    "Studienbeirat": "Berät zu Studium, Lehre und Studienordnungen.",
    "Prüfungsausschuss": "Zuständig für Prüfungsangelegenheiten und Anerkennungen.",
    "QV-Kommission": "Entscheidet über die Verwendung der Qualitätsverbesserungsmittel.",
    "Raumausschuss": "Plant die Nutzung und Vergabe der Räume.",
    "Beauftragte": "Beauftragte des Fachbereichs für besondere Aufgaben.",
}


def gremium_book(name: str) -> Book:
    url = f"{HSBI}/gestaltung/{GREMIEN_SLUGS[name]}"
    desc = f"<p>{GREMIEN_INFO[name]}</p><p>Offizielle Informationen: {link(url, name + ' auf hsbi.de')}.</p>"
    if name == "Beauftragte":
        pages = [
            Page("Gleichstellungsbeauftragte", BSP + p("Aufgaben und Sprechzeiten (Beispiel): Kim Beispiel."),
                 tags=[tag("Galerie", "aus")]),
            Page("Beauftragte für Studierende mit Behinderung",
                 BSP + p("Beratung zu Nachteilsausgleich (Beispiel): Jo Beispiel."), tags=[tag("Galerie", "aus")]),
            Page("Internationalisierung", BSP + p("Ansprechperson für Austausch (Beispiel): Sam Beispiel."),
                 tags=[tag("Galerie", "aus")]),
        ]
    else:
        pages = [
            Page("Aufgaben", BSP + p(GREMIEN_INFO[name], "Weitere Aufgaben laut Ordnung (Beispiel)."),
                 tags=[tag("Galerie", "aus")]),
            Page("Zusammensetzung", BSP + ul("Vorsitz: Kim Beispiel", "Mitglied: Sam Beispiel",
                                             "Mitglied: Jo Beispiel", "Studentisches Mitglied: Luca Beispiel"),
                 tags=[tag("Galerie", "aus")]),
            Page("Sitzungstermine", BSP + ul("15.01.2027, 14 Uhr", "12.03.2027, 14 Uhr", "07.05.2027, 14 Uhr"),
                 tags=[tag("Galerie", "aus")]),
        ]
    return Book(name, desc, tags=[tag("Gremium", name)], pages=pages)


# ---------------------------------------------------------------------------
# Organisation (intern)
# ---------------------------------------------------------------------------
NO_PERSONAL = ('<p class="callout warning">Hier steht nur, <em>wie</em> Arbeitszeiten erfasst werden. '
               "Keine Stundenzettel und keine personenbezogenen Daten ins Wiki.</p>")
NO_PASSWORDS = ('<p class="callout danger">Keine Passwörter ins Wiki. Zugangsdaten liegen im Passwortmanager '
                "(geteilter Tresor). Bookstack speichert jede Version einer Seite.</p>")


def pg(name: str, html: str, key: str | None = None) -> Page:
    return Page(name, BSP + html, tags=[tag("Galerie", "aus")], key=key)


def zugaenge(group: str) -> Page:
    return pg("Übersicht der Zugänge", NO_PASSWORDS + "<table><thead><tr><td>Zugang</td><td>verwaltet in</td>"
              "<td>vergibt</td></tr></thead><tbody>"
              "<tr><td>Hochschulkonto</td><td>DVZ</td><td>DVZ nach Vertragsbeginn</td></tr>"
              "<tr><td>Wiki (Bookstack)</td><td>Wiki-Administration</td><td>Admin</td></tr>"
              f"<tr><td>Schlüssel/Transponder</td><td>Hausverwaltung</td><td>Betreuung der {group}</td></tr>"
              "</tbody></table>")


SHK_BOOK = Book(
    "SHK", "<p>Interne Informationen für studentische Hilfskräfte. Nur für SHK, WHK und Editoren sichtbar.</p>",
    internal="SHK",
    chapters=[
        Chapter("Einarbeitung", pages=[
            Page("Erste Woche", BSP + p("Checkliste für den Start (auch als PDF im Anhang).")
                 + ol("Vertrag und Unterlagen abgeben.", "Hochschulkonto aktivieren.",
                      "Einweisung in die Werkstatt."),
                 tags=[tag("Galerie", "aus")], media=["orga-checkliste-pdf"]),
            pg("Ansprechpersonen", ul("Betreuung: Kim Beispiel", "Vertretung: Jo Beispiel")),
        ]),
        Chapter("Arbeitszeiterfassung", pages=[
            pg("Arbeitszeiten erfassen", NO_PERSONAL + p(
                "Arbeitszeiten werden monatlich im Zeiterfassungsbogen der Personalabteilung eingetragen und "
                "bis zum 5. des Folgemonats bei der Betreuung abgegeben (Beispiel)."), key="arbeitszeit"),
        ]),
        Chapter("Übergabe", pages=[
            pg("Übergabe zum Semesterwechsel", p("Was bei einem Wechsel übergeben wird.")
               + ul("Offene Aufgaben", "Laufende Termine", "Ablage und Ordner")),
        ]),
        Chapter("Abläufe", pages=[
            pg("Werkstattdienst", p("Ablauf eines Dienstes von Öffnen bis Abschließen (Beispiel).")),
            pg("Krankmeldung", p("Wen informieren, bis wann (Beispiel).")),
        ]),
        Chapter("Zugänge", pages=[zugaenge("SHK")]),
        Chapter("Team Öffentlichkeitsarbeit", "<p>Übergabe, Abläufe und Zugänge des Teams.</p>", pages=[
            pg("Übergabe Öffentlichkeitsarbeit", p("Stand der Kanäle, geplante Beiträge, offene Anfragen (Beispiel).")),
            pg("Redaktionsablauf", ol("Thema sammeln.", "Text und Bild abstimmen.", "Freigabe einholen.",
                                      "Veröffentlichen.")),
            pg("Zugänge Social Media", NO_PASSWORDS + p("Welche Konten es gibt und wer sie vergibt (Beispiel).")),
        ]),
    ])

WHK_BOOK = Book(
    "WHK", "<p>Interne Informationen für wissenschaftliche Hilfskräfte. Nur für WHK und Editoren sichtbar.</p>",
    internal="WHK",
    chapters=[
        Chapter("Einarbeitung", pages=[pg("Erste Schritte", p("Start als WHK im Fachbereich (Beispiel)."))]),
        Chapter("Arbeitszeiterfassung", pages=[
            pg("Arbeitszeiten erfassen", p("Es gilt dasselbe Verfahren wie für SHK:") + "{{include:arbeitszeit}}"),
        ]),
        Chapter("Übergabe", pages=[pg("Übergabe bei Vertragsende", p("Checkliste für die Übergabe (Beispiel)."))]),
        Chapter("Abläufe", pages=[pg("Lehrunterstützung", p("Abläufe in der Lehrunterstützung (Beispiel)."))]),
        Chapter("Zugänge", pages=[zugaenge("WHK")]),
    ])

AUSHILFEN_BOOK = Book(
    "Aushilfen", "<p>Informationen für kurzfristige Jobs, z. B. Eventfotografie.</p>",
    internal="Aushilfe",
    chapters=[
        Chapter("Einstieg", pages=[pg("Kurzinfo", p("Was Aushilfen vor dem ersten Einsatz wissen müssen."))]),
        Chapter("Ablauf eines Einsatzes", pages=[pg("Eventfotografie", ol(
            "Briefing mit der Öffentlichkeitsarbeit.", "Fotografieren vor Ort.", "Auswahl und Abgabe."))]),
        Chapter("Abrechnung", pages=[pg("Vergütung abrechnen", p("Formular und Fristen (Beispiel)."))]),
        Chapter("Bildrechte und Abgabe der Fotos", pages=[pg("Bildrechte", p(
            "Nutzungsrechte, Einwilligungen abgebildeter Personen und Abgabe über die Cloud (Beispiel)."))]),
    ])

def task_list(*items) -> str:
    """Aufgabenliste wie im WYSIWYG-Editor. Ein Tupel (Text, [Unterpunkte]) erzeugt einen verschachtelten Punkt."""
    def li(item) -> str:
        if isinstance(item, tuple):
            text, subs = item
            return (f'<li class="task-list-item"><input type="checkbox" disabled="disabled">{text}'
                    f"{task_list(*subs)}</li>")
        return f'<li class="task-list-item"><input type="checkbox" disabled="disabled">{item}</li>'
    return "<ul>" + "".join(li(i) for i in items) + "</ul>"


INFOTAG_AUFGABEN = task_list(
    ("Beamer im Audimax aufbauen", ["Kabel prüfen", "Testbild einstellen"]),
    "Flyer im Foyer auslegen",
    "Raum aufschließen",
    "Raum aufschließen",
)


def infotag(name: str, intro: str) -> Page:
    return pg(name, p(intro) + INFOTAG_AUFGABEN)


VERANSTALTUNGEN_BOOK = Book(
    "Veranstaltungen (Beispiel)",
    "<p>Beispielbuch für Aufgabenlisten bei Veranstaltungen. Sichtbar für Angestellte, Lehrende, WHK und Editoren.</p>",
    internal="Veranstaltungen",
    pages=[
        infotag("Infotag – Vorlage (Beispiel)",
                "Vorlage für den Infotag: Kopie anlegen und die Aufgaben beim Aufbau abhaken."),
        infotag("Infotag 14.03.2027 (Beispiel)", "Aufgaben für den Infotag am 14.03.2027."),
    ])

# ---------------------------------------------------------------------------
# Regale
# ---------------------------------------------------------------------------
SHELVES: list[Shelf] = [
    Shelf(name, f"<p>Inhalte der Studienrichtung {full}.</p>", study_books(full), links_to=links)
    for name, full, links in STUDIENRICHTUNGEN
] + [
    Shelf("Werkstätten", "<p>Alle Werkstätten des Fachbereichs, interdisziplinär genutzt.</p>", WERKSTAETTEN),
    Shelf("Gremien", "<p>Gremien und Beauftragte des Fachbereichs.</p>", [gremium_book(n) for n in GREMIEN_SLUGS]),
    Shelf("Organisation", "<p>Interne Informationen für Hilfskräfte. Nicht öffentlich.</p>",
          [SHK_BOOK, WHK_BOOK, AUSHILFEN_BOOK, VERANSTALTUNGEN_BOOK], internal=True),
]

COMMENT = "comment-create-all"
ROLES = [
    {"display_name": "SHK", "permissions": [COMMENT],
     "description": "Studentische Hilfskräfte: lesen das Buch SHK. Regal- und Buchrechte setzt der Admin."},
    {"display_name": "WHK", "permissions": [COMMENT],
     "description": "Wissenschaftliche Hilfskräfte: lesen die Bücher SHK und WHK. Regal- und Buchrechte setzt der Admin."},
    {"display_name": "Aushilfe", "permissions": [COMMENT],
     "description": "Kurzfristige Aushilfen: lesen das Buch Aushilfen. Regal- und Buchrechte setzt der Admin."},
    {"display_name": "Angestellte", "permissions": [COMMENT, "templates-manage"],
     "description": "Angestellte: bearbeiten das Buch Veranstaltungen. Regal- und Buchrechte setzt der Admin."},
    {"display_name": "Lehrende", "permissions": [COMMENT, "templates-manage"],
     "description": "Lehrende: bearbeiten das Buch Veranstaltungen. Regal- und Buchrechte setzt der Admin."},
]

USERS = [
    {"name": "Kim Editor", "email": "kim.editor@beispiel.test", "roles": ["Editor"]},
    {"name": "Sam SHK", "email": "sam.shk@beispiel.test", "roles": ["Viewer", "SHK"]},
    {"name": "Jo WHK", "email": "jo.whk@beispiel.test", "roles": ["Viewer", "WHK"]},
    {"name": "Luca Aushilfe", "email": "luca.aushilfe@beispiel.test", "roles": ["Viewer", "Aushilfe"]},
    {"name": "Alex Angestellte", "email": "alex.angestellte@beispiel.test", "roles": ["Viewer", "Angestellte"]},
    {"name": "Robin Lehrende", "email": "robin.lehrende@beispiel.test", "roles": ["Viewer", "Lehrende"]},
]
