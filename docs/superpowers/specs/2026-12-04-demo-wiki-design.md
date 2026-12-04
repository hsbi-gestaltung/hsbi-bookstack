# Demo-Wiki: Grundgerüst mit Beispielinhalten

Stand: 04.12.2026 · Status: freigegeben (04.12.2026) · interne Bücher: Hilfskräfte nur lesen, Bearbeitung durch die Rolle Editor

## Wozu

Das Wiki des FB Gestaltung soll eine feste Struktur bekommen: Regale nach Studienrichtungen, ein Regal für die interdisziplinär genutzten Werkstätten, eines für die Gremien und ein geschütztes Regal „Organisation“ für interne Inhalte der Hilfskräfte (siehe `Notiz-Interne-Bereiche.md`).

Diese Struktur wird zunächst **nur als Demo** in der lokalen Instanz aufgebaut und mit Beispielmaterial gefüllt. Zwei Zwecke:

1. **Vorführen**: zeigen, wie das Wiki aussieht, wie öffentliche und interne Bereiche nebeneinander funktionieren und wie Werkstattseiten mit Galerie und QR-Etikett wirken.
2. **Anleitung verfeinern**: an realistischen Inhalten die Anleitung (`Tutorial/Bookstack-Anleitung.md`) überarbeiten, vor allem die Teile zu internen Bereichen, Rollen und Berechtigungen.

Was davon später in die Produktivinstanz übernommen wird (Regale, Rollen, Rechte), wird gesondert besprochen. Das Werkzeug soll das aber schon ermöglichen.

## Ziele

- Komplettes Gerüst aus Regalen, Büchern, Kapiteln und Seiten wie unten beschrieben, in der lokalen Instanz `http://localhost:8081`.
- Rollen und Rechte so gesetzt, wie sie im Betrieb gedacht sind; mit je einem Demo-Konto pro Rolle vorführbar.
- Drei Werkstätten voll ausgearbeitet (Galerie mit Videos und PDFs, QR-Etikett).
- Per Skript erzeugt, wiederholbar und wieder entfernbar.

## Nicht-Ziele

- Keine echten Inhalte, keine echten Personen, keine echten Zugangsdaten.
- Keine Übertragung auf den Produktivserver (eigenes Thema).
- Keine Änderungen am Theme, am Konverter oder an der Anleitung selbst (die Anleitung wird danach anhand der Demo überarbeitet).
- Keine Anmeldung über HSBI-Kennung (LDAP/SAML), weiter lokale Konten.

## Anti-Ziele (wäre ein Fehlschlag, auch wenn es technisch läuft)

- Interne Inhalte (Regal Organisation) sind für Gäste oder falsche Rollen sichtbar, auch nicht über Suche, Startseite, „Kürzliche Aktivität“, Regalansicht oder Anhang-Links.
- Demo-Inhalte sehen echt aus und könnten mit realen Angaben verwechselt werden (Namen, Räume, Telefonnummern). Alles muss erkennbar Beispiel sein.
- Passwörter oder Tokens landen im Wiki, im Repository oder in Ausgaben.
- Das vorhandene Buch „CD-Test“ und seine Anhänge werden verändert oder gelöscht.

## Rahmenbedingungen

- Bookstack **v26.09.3** (lokal, Docker, Port 8081), Theme `hsbi-fb1`, Dienst `transcoder` läuft mit.
- Zugriff über die **REST-API** mit einem Admin-Token. Token-ID und -Secret liegen in einer `.env` neben dem Skript (durch `.gitignore` abgedeckt, Muster `.env`), nie im Code.
- Theme-Konventionen: Galerie zeigt Video- und PDF-Anhänge einer Seite; abschaltbar mit Schlagwort `Galerie` = `aus`. QR-Etikett erscheint auf jeder Seite für Nutzer mit Bearbeitungsrecht.
- Rechte eines Regals gehen **nicht** auf die Bücher über; Rechte werden pro Buch (bzw. Kapitel) gesetzt.
- **Öffentlicher Zugriff** ist in der Instanz derzeit **aus** (`app-public` nicht gesetzt). Er lässt sich nicht über die API schalten. Der Admin schaltet ihn unter *Einstellungen → Anpassung → Öffentlicher Zugriff* selbst ein; das Skript prüft am Ende, ob Gäste lesen können, und weist sonst darauf hin.

## Ansätze

| Ansatz | Vorteile | Nachteile |
|---|---|---|
| **A: Python-Skript über die REST-API** (gewählt) | offizielle, update-stabile Schnittstelle; dasselbe Skript kann später Teile (nur Struktur, Rollen, Rechte) gegen die Produktivinstanz anlegen | etwas mehr Code |
| B: `seed.php` per `php artisan tinker` erweitern | schnell, baut auf der Screenshot-Demo auf | nutzt Bookstack-Interna, kann bei Updates brechen; für Produktivübertragung ungeeignet |
| C: von Hand in der Oberfläche | kein Code | ca. 35 Bücher plus Rechte: zu langsam, fehleranfällig, nicht wiederholbar |

Entscheidung: **A**, weil die spätere Übertragung in den Betrieb absehbar ist.

## Struktur

Namen der Studienrichtungen werden in Texten immer ausgeschrieben; Kürzel nur in Klammern im Regalnamen.

### Regale

| Regal | Bücher | Sichtbarkeit |
|---|---|---|
| Kommunikationsdesign (KD) | 2–3 Beispielbücher | öffentlich |
| Fotografie & Bildmedien (FuB) | 2–3 Beispielbücher | öffentlich |
| Digital Media & Experiment (DMX) | 2–3 Beispielbücher | öffentlich |
| Mode (M) | 2–3 Beispielbücher | öffentlich |
| Werkstätten | 20 Werkstatt-Bücher | öffentlich |
| Gremien | 7 Gremien-Bücher | öffentlich |
| Organisation | SHK, WHK, Aushilfen | **intern** |

### Studienrichtungs-Regale

- Beispielbücher je Studienrichtung, z. B. „Studienverlauf & Module“, „Abschlussarbeiten“ (je mit 2–4 kurzen Platzhalterseiten). Konkrete Buchtitel: Entscheidung des Builders.
- **Werkstätten werden nicht in diese Regale gestellt** (Entscheidung: Variante A). Stattdessen enthält die **Regalbeschreibung** Links auf die genutzten Werkstatt-Bücher:

| Regal | verlinkte Werkstätten |
|---|---|
| Kommunikationsdesign | Analoge Druckwerkstatt, Digitale Druckwerkstatt, Buchbindewerkstatt, Handsatzwerkstatt, Siebdruckwerkstatt Grafik, Institut für Buchgestaltung, Zeichensaal, Computer Labs |
| Fotografie & Bildmedien | Fotografielabore, Fotografiewerkstätten, Bildbearbeitung (ehemals Scanstraße), Rahmenlager, Digitale Druckwerkstatt |
| Digital Media & Experiment | Animation Lab, Interaction Design Lab, Expanded Cinema, Video/Audio Lab, Computer Labs |
| Mode | Nähwerkstätten, Stricklabor, Siebdruckwerkstatt Mode, Objektwerkstatt |

Die Zuordnung ist aus den Werkstattnamen abgeleitet und für die Demo gut genug; für den Betrieb muss sie fachlich geprüft werden.

### Regal Werkstätten

Ein Buch je Werkstatt, Namen laut Seitenleiste von hsbi.de/gestaltung/werkstaetten (ohne die zentralen Einträge „Datenverarbeitungszentrale“ und „IT Services“; die DVZ wird nur aus „Computer Labs“ verlinkt):

Analoge Druckwerkstatt · Animation Lab · Bildbearbeitung (ehemals Scanstraße) · Buchbindewerkstatt · Computer Labs · Digitale Druckwerkstatt · Expanded Cinema · Fotografielabore · Fotografiewerkstätten · Handsatzwerkstatt · Institut für Buchgestaltung · Interaction Design Lab · Nähwerkstätten · Objektwerkstatt · Rahmenlager · Siebdruckwerkstatt Grafik · Siebdruckwerkstatt Mode · Stricklabor · Video/Audio Lab · Zeichensaal

**Alle 20 Bücher** bekommen:
- Kurzbeschreibung mit Link auf die jeweilige HSBI-Seite (`https://www.hsbi.de/gestaltung/werkstaetten/<slug>`)
- Schlagwort `Werkstatt` = `<Name>` und `Raum` = Platzhalter
- eine Seite „Öffnungszeiten & Ansprechpartner“ mit Platzhaltertext (Schlagwort `Galerie` = `aus`)

**Voll ausgearbeitet** (Objektwerkstatt, Fotografiewerkstätten, Nähwerkstätten), zusätzlich:
- Kapitel „Geräte“ mit 2–4 Geräteseiten (Einleitung, Sicherheitshinweis als Callout, Tabelle „Technische Daten“, Kurzanleitung, Ansprechpartner), angelehnt an `Tutorial/assets/screenshots/seed.php`
- Kapitel „Sicherheit“ mit einer Seite „Sicherheitsregeln“, die in jede Geräteseite per `{{@<id>}}` eingebettet wird (zeigt das Einbetten)
- je Geräteseite 1–2 Demo-Videos und ein Demo-PDF (Betriebsanleitung) als Anhänge, damit Galerie und Player sichtbar sind. Mindestens ein Video als `.mov`/HEVC, damit der Konverter vorgeführt werden kann.
- Demo-Medien werden lokal erzeugt wie in `mkmedia.sh` (Titelkarte + Ton, ffmpeg; PDF per Chrome headless). Gerätenamen passend zur Werkstatt, z. B. Objektwerkstatt: Formatkreissäge, Bandsäge, Lasercutter, 3D-Drucker; Fotografiewerkstätten: Blitzanlage, Großformatkamera; Nähwerkstätten: Industrienähmaschine, Overlock.

### Regal Gremien

Ein Buch je Gremium (laut Seitenleiste hsbi.de/gestaltung/fachbereichsrat): Fachbereichsrat, Fachschaftsrat, Studienbeirat, Prüfungsausschuss, QV-Kommission, Raumausschuss, Beauftragte.

Je Buch: Beschreibung mit Link zur HSBI-Seite, Seiten „Aufgaben“, „Zusammensetzung“ (Platzhalter-Personen), „Sitzungstermine“. **Keine Protokolle** in der Demo (oft nicht öffentlich). Bei „Beauftragte“ statt dessen eine Seite je Beispiel-Beauftragung.

### Regal Organisation (intern)

| Buch | Kapitel |
|---|---|
| SHK | Einarbeitung · Arbeitszeiterfassung · Übergabe (allgemein, z. B. Semesterwechsel) · Abläufe · Zugänge · Team Öffentlichkeitsarbeit (Übergabe, Abläufe und Zugänge dieses Teams; normales Kapitel ohne eigene Rechte) |
| WHK | Einarbeitung · Arbeitszeiterfassung · Übergabe · Abläufe · Zugänge |
| Aushilfen | Einstieg · Ablauf eines Einsatzes · Abrechnung · Bildrechte und Abgabe der Fotos |

Inhaltliche Leitplanken (stehen auch als Hinweis-Callout in den Seiten):
- **Arbeitszeiterfassung** beschreibt nur das *Wie*. Keine Stundenzettel, keine personenbezogenen Daten.
- **Zugänge** nennt nur *welcher* Zugang, wo er verwaltet wird und wer ihn vergibt. **Keine Passwörter** (Passwortmanager; Bookstack hält alte Versionen).
- Gleiche Inhalte für SHK und WHK (z. B. Arbeitszeiterfassung) gibt es nur einmal im Buch SHK; das Buch WHK bettet sie per `{{@<id>}}` ein. Hinweis: Wer das Buch SHK nicht lesen darf, sieht eingebettete Inhalte daraus nicht. Da WHK das Buch SHK lesen dürfen, passt das.

## Rollen, Rechte, Demo-Konten

### Rollen

| Rolle | neu? | Systemrechte |
|---|---|---|
| Admin, Editor, Viewer, Public, Dienstkonto Video-Konverter | vorhanden | unverändert |
| **SHK** | neu | keine allgemeinen Inhaltsrechte; Leserecht kommt aus dem Buch. **Nur lesen** (Entscheidung 04.12.2026) |
| **WHK** | neu | wie SHK |
| **Aushilfe** | neu | wie SHK |

Kein `access-api` für diese Rollen; die Rechteprüfung am Ende läuft über eine normale Web-Anmeldung per HTTP *(Builder-Entscheidung)*.

Personen bekommen zusätzlich die Rolle **Viewer** (bzw. Editor), damit sie die öffentlichen Bereiche lesen können.

### Rechte pro Buch (über `/api/content-permissions`)

Öffentliche Bücher: keine eigenen Rechte, Standardwerte gelten.

| Inhalt | „Alle anderen“ | lesen | bearbeiten (anlegen, ändern, löschen) |
|---|---|---|---|
| Buch SHK | keine Rechte, Standardwerte aus | SHK, WHK | **Editor** (lesen und bearbeiten) |
| Buch WHK | keine Rechte | WHK | **Editor** (lesen und bearbeiten) |
| Buch Aushilfen | keine Rechte | Aushilfe | **Editor** (lesen und bearbeiten) |
| alle drei internen Bücher | | zusätzlich **Dienstkonto Video-Konverter**: lesen und aktualisieren | |

Das Regal „Organisation“ selbst bekommt ebenfalls „Alle anderen“ = keine Rechte und Lesen für SHK, WHK, Aushilfe, Editor, damit Gäste nicht einmal das leere Regal sehen.

Folge dieser Regelung: **Jede Person mit der Rolle Editor sieht und bearbeitet alle internen Bücher**, auch Werkstatt-Editoren. Das ist für die Demo so gewollt (Entscheidung 04.12.2026); für den Betrieb ist es Teil der offenen Frage 5 in `Notiz-Interne-Bereiche.md`.

### Demo-Konten

Je Rolle ein Konto, erkennbar als Beispiel (`@beispiel.test`), zufällige Passwörter:

| Konto | Rollen |
|---|---|
| Kim Editor | Editor |
| Sam SHK | Viewer, SHK |
| Jo WHK | Viewer, WHK |
| Luca Aushilfe | Viewer, Aushilfe |

Zugangsdaten landen in `demo-creds.json` neben dem Skript (in `.gitignore` aufnehmen), nicht in der Ausgabe.

## Das Skript

- Ort: `hsbi-bookstack/scripts/demo-wiki/` (Skript, Inhaltsdefinitionen, Medien-Erzeugung, `.env.example`, `LIESMICH.md`).
- Python 3, nur Standardbibliothek oder `requests` (Entscheidung des Builders).
- **Wiederholbar**: ein zweiter Lauf legt nichts doppelt an (Abgleich über Namen im jeweiligen Elternobjekt; Rollen und Konten über Namen bzw. E-Mail) und setzt Rechte erneut.
- **`--reset`**: entfernt alle vom Skript angelegten Regale, Bücher, Rollen und Konten (Inhalte landen im Papierkorb). Das Buch „CD-Test“ bleibt in jedem Fall unberührt. Wie das Skript seine Objekte wiedererkennt (Statusdatei mit IDs oder Abgleich über die Inhaltsdefinition): Entscheidung des Builders.
- **Teilläufe** sind vorgesehen, damit später nur Struktur/Rollen/Rechte ohne Beispielinhalte gegen eine andere Instanz laufen können (z. B. `--nur-struktur`). Ziel-URL kommt aus der `.env`. *(Builder-Entscheidung)* `--nur-struktur` umfasst: Regale, Bücher (Name, Beschreibung, Schlagwörter, Links), leere Kapitel der internen Bücher, Rollen und alle Rechte. **Keine** Seiten, Medien, Demo-Konten. Die Inhaltsdefinition trennt deshalb klar zwischen Struktur und Beispielinhalt.
- **Ausgangslage** (geprüft am 04.12.2026): Die Instanz enthält nur das Buch „CD-Test“ (1 Seite, 14 Anhänge), die Rollen Admin, Editor, Viewer, Public, Dienstkonto Video-Konverter und 3 Konten. Die Inhalte aus `seed.php` (Regal „Werkstätten FB Gestaltung“ usw.) lagen in einer anderen Demo-Instanz und sind hier nicht vorhanden. Das Skript übernimmt nie Objekte, die es nicht selbst angelegt hat. Findet es eine gleichnamige Rolle oder ein gleichnamiges Regal, das nicht von ihm stammt, bricht es mit einer Meldung ab.
- **Links auf hsbi.de**: Werkstätten unter `https://www.hsbi.de/gestaltung/werkstaetten/<slug>` (z. B. `analoge-druckwerkstatt`, `animationlab`, `scanstrasse`, `buchbindewerkstatt`, `computerlabs`, `druckwerkstatt`, `expandedcinema`, `fotografielabore`, `fotografiewerkstaetten`, `handsatzwerkstatt`, `ifb`, `interactiondesignlab`, `naehwerkstatt`, `objektwerkstatt`, `rahmenlager`, `siebdruck`, `siebdruck-mode`, `stricklabor`, `videolab`, `zeichensaal`); Gremien unter `https://www.hsbi.de/gestaltung/<slug>` (`fachbereichsrat`, `fachschaftsrat`, `studienbeirat`, `pruefungsausschuss`, `qv-kommission`, `raumausschuss`, `beauftragte`); DVZ `https://www.hsbi.de/dvz`.
- **Prüfung am Ende** (Teil des Skripts): mit einem Demo-Konto pro Rolle und als Gast über die API bzw. per HTTP prüfen, dass interne Bücher, deren Seiten, Suche und Anhang-Links nur für die vorgesehenen Rollen erreichbar sind. Ergebnis als kurze Tabelle ausgeben.

## Was beim Builder liegt

- konkrete Titel und Texte der Beispielbücher und -seiten (deutsch, sachlich, erkennbar als Beispiel)
- Gerätelisten der drei ausgearbeiteten Werkstätten
- Aufbau des Skripts, Wiedererkennung der eigenen Objekte, CLI-Optionen im Detail
- wie die Rechteprüfung als Gast technisch läuft (Gast hat keinen API-Token; HTTP-Abruf der Seiten-URLs genügt)

## Danach

1. Admin schaltet den öffentlichen Zugriff ein (falls noch aus) und führt die Demo vor.
2. Anleitung anhand der Demo überarbeiten (Liste in `Notiz-Interne-Bereiche.md`, Abschnitt „Anpassungen an der Anleitung“).
3. Übertragung in die Produktivinstanz besprechen.
