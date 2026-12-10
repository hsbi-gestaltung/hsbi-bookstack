# HSBI-Abgleich

Meldet, wenn sich eine im Wiki verlinkte hsbi.de-Seite ändert. Das Wiki verlinkt auf hsbi.de, statt Inhalte zu kopieren; ändert sich die Quelle, prüft ein Editor die Kurzinfo und bestätigt. Es wird nichts automatisch übernommen.

## Ablauf

1. Seiten mit dem Schlagwort `HSBI-Quelle` = vollständige URL werden gesucht (eine URL pro Schlagwort, mehrere pro Seite möglich).
2. Jede URL wird abgerufen und der Haupttext (`<div id="text">`, ohne Navigation, Kopf, Fuß, Skripte) per SHA-256 verglichen. PDFs: Hash der Datei, kein Textvergleich.
3. Erster Lauf je URL: Ausgangsstand wird still gespeichert.
4. Änderung: im Buch `Wiki-Pflege` entsteht (oder aktualisiert sich) **eine** Seite je URL: `HSBI-Änderung: <Titel>`, Schlagwörter `HSBI-Quelle` = URL und `Status` = `offen`. Inhalt: Zeitpunkt, Link zur Quelle, betroffene Wiki-Seiten, Diff (`-` alt, `+` neu, gekürzt), Anleitung.
5. Ändert sich die Quelle erneut, solange `offen`, wird die Seite aktualisiert. Der Vergleichsstand bleibt die zuletzt bestätigte Fassung.
6. Ein Editor setzt `Status` auf `erledigt`. Beim nächsten Lauf gilt der aktuelle Text als neuer Ausgangsstand.

Die Prüfseite ist der Hauptalarm. Mail ist auf der Demo-Instanz nicht konfiguriert. Editoren sollten das Buch `Wiki-Pflege` beobachten (Beobachten / Watch), dann verschickt BookStack Mails, sobald `MAIL_*` gesetzt ist. Eine Kommentar-API gibt es in v26.09.3 (`/api/comments`), sie wird hier nicht genutzt.

## Abruf-Regeln

- Nur `https://www.hsbi.de/`; andere Hosts werden mit Warnung übersprungen. Nur URLs aus den Schlagwörtern.
- Allgemeiner User-Agent `HSBI-Abgleich/1.0 (Wiki-Linkpruefung; read-only)`.
- `robots.txt` wird je Lauf gelesen: `Disallow` wird beachtet, `Crawl-delay` (aktuell 10 s) wird zwischen allen Abrufen eingehalten. Ist robots.txt nicht lesbar, wird nichts abgerufen.
- Netzwerkfehler: Log, keine Prüfseite, neuer Versuch im nächsten Lauf.

## Konfiguration (Umgebungsvariablen)

| Variable | Bedeutung |
|---|---|
| `BOOKSTACK_URL`, `BOOKSTACK_TOKEN_ID`, `BOOKSTACK_TOKEN_SECRET` | API-Zugang des Dienstkontos "Dienstkonto HSBI-Abgleich" |
| `BOOKSTACK_PUBLIC_URL` | Basis für Links in Prüfseiten (Standard `BOOKSTACK_URL`) |
| `STATE_PATH` | Statusdatei (Standard `./abgleich-state.json`, im Container `/data/...`) |
| `INTERVAL` | Sekunden zwischen Läufen im Schleifenmodus (Standard 86400) |

## Aufruf

```sh
cd scripts/hsbi-abgleich
set -a; . ./abgleich.env; set +a
python3 abgleich.py --dry-run   # nichts schreiben, nur anzeigen
python3 abgleich.py --once      # ein Lauf (Cron)
python3 abgleich.py             # Schleife alle INTERVAL Sekunden
```

Tests (ohne Netz): `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python3 -m pytest -q` oder `python3 -m unittest discover -s tests -t .`

## Hinweise

- Die Statusdatei ist die Referenz der bestätigten Fassungen; geht sie verloren, wird beim nächsten Lauf neu als Ausgangsstand gespeichert (offene Prüfseiten werden wiederverwendet).
- Wird eine Prüfseite gelöscht, legt der nächste erkannte Unterschied sie neu an.
- Ändert sich der Seitenaufbau von hsbi.de so, dass `#text` fehlt, wird auf `#middle_col`, `#wrapper_main`, dann `<body>` ausgewichen; das kann einmalig Meldungen auslösen.
