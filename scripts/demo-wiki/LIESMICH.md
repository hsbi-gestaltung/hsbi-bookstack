# Demo-Wiki anlegen

Legt über die Bookstack-API das Grundgerüst des Wikis mit Beispielinhalten an: sieben Regale (vier Studienrichtungen, Werkstätten, Gremien, Organisation), 20 Werkstatt-Bücher (drei davon ausgearbeitet mit Videos, PDFs und QR-Etiketten), sieben Gremien, die internen Bücher SHK, WHK und Aushilfen, die Rollen SHK, WHK, Aushilfe, Angestellte und Lehrende, das Beispielbuch Veranstaltungen mit Aufgabenlisten, Rechte und je ein Demo-Konto pro Rolle.

Hintergrund und Entscheidungen: `docs/superpowers/specs/2026-12-04-demo-wiki-design.md`.

Benötigt: Python 3 (nur Standardbibliothek). Für Demo-Videos und PDFs außerdem `ffmpeg` und Google Chrome. Fehlen sie, legt das Skript die Seiten ohne Anhänge an.

## Einrichten

1. In Bookstack als Admin unter *Profil → Zugangs-Token* einen API-Token anlegen.
2. `.env.example` nach `.env` kopieren und `BOOKSTACK_URL`, `BOOKSTACK_TOKEN_ID` und `BOOKSTACK_TOKEN_SECRET` eintragen. `.env` wird nicht eingecheckt.

## Aufrufe

```bash
python3 demo_wiki.py                       # alles anlegen und prüfen
python3 demo_wiki.py --fonts ../../../Tutorial/assets   # Medien in der Hausschrift (HSBILausanne-300/-600.otf)
python3 demo_wiki.py --nur-pruefen         # nur prüfen (Zugriff und Checklisten, schreibt dabei Haken)
python3 demo_wiki.py --nur-struktur        # nur Regale, Bücher, leere interne Kapitel, Rollen, Rechte
python3 demo_wiki.py --reset               # alles vom Skript Angelegte wieder entfernen
```

- **Wiederholbar:** Ein zweiter Lauf legt nichts doppelt an. Was das Skript angelegt hat, steht in `demo-state.json`.
- **Rechte der eigenen Rollen:** Bei jedem Lauf setzt das Skript die Rechte seiner Rollen (SHK, WHK, Aushilfe, Angestellte, Lehrende) neu. Von Hand ergänzte Rechte an diesen Rollen werden überschrieben.
- **Fremde Inhalte bleiben unberührt:** Gibt es schon ein gleichnamiges Regal, Buch, eine Rolle oder ein Konto, das nicht vom Skript stammt, bricht es mit einer Meldung ab.
- **`--nur-struktur`** ist für eine spätere Übertragung auf den echten Server gedacht: keine Beispielseiten, keine Medien, keine Demo-Konten.
- **`--reset`** löscht Konten, Regale, Bücher (Inhalte landen im Papierkorb) und Rollen, die in `demo-state.json` stehen, und die Datei `demo-creds.json`.
- Bookstack begrenzt API-Aufrufe pro Minute. Das Skript wartet dann kurz, ein vollständiger Lauf dauert deshalb einige Minuten.

## Demo-Konten

Die Zugangsdaten stehen nach dem Lauf in `demo-creds.json` (nicht eingecheckt, nur für dich lesbar):

| Konto | Rollen | sieht intern |
|---|---|---|
| Kim Editor | Editor | alle internen Bücher, darf sie bearbeiten |
| Sam SHK | Viewer, SHK | Buch SHK |
| Jo WHK | Viewer, WHK | Bücher SHK und WHK |
| Luca Aushilfe | Viewer, Aushilfe | Buch Aushilfen |
| Alex Angestellte | Viewer, Angestellte | Buch Veranstaltungen (Beispiel), darf dort bearbeiten |
| Robin Lehrende | Viewer, Lehrende | Buch Veranstaltungen (Beispiel), darf dort bearbeiten |

## Rollen für die Checklisten

Die Rollen **Angestellte** und **Lehrende** haben *Kommentare erstellen (alle)* und *Seitenvorlagen verwalten*. Die Rollen **SHK**, **WHK** und **Aushilfe** bekommen *Kommentare erstellen (alle)*, damit sie abhaken dürfen. Abhaken setzt dieses Recht voraus.

## Prüfung

Am Ende meldet sich das Skript als Gast und mit jedem Demo-Konto an und prüft für jedes interne Buch: Buchseite, eine Seite, Anhänge und die Suche. Die Tabelle zeigt „erwartet“ und „tatsächlich“. Abweichungen sind mit FEHLER markiert, der Exitcode ist dann 1.

**Öffentlicher Zugriff:** Lässt sich nicht über die API schalten. Ist er aus, sehen Gäste gar nichts. Einschalten unter *Einstellungen → Anpassung → Öffentlicher Zugriff*.

## Checklisten-Prüfung

Nach der Zugriffsprüfung (auch bei `--nur-pruefen`) testet das Skript die interaktiven Checklisten auf `Infotag 14.03.2027 (Beispiel)` mit echten Web-Sitzungen von Jo WHK, Robin Lehrende, Kim Editor und Sam SHK: Abhaken, doppeltes Abhaken, unbekannter Punkt, fehlendes Kommentarrecht, unsichtbare Seite, fehlendes CSRF-Token, fremden Haken entfernen (mit und ohne Recht), HTML-, Text- und PDF-Export, Versionsansicht und Opt-out per Schlagwort `Checkliste`=`aus`. Es setzt dafür das Opt-out-Schlagwort kurz auf der Beispielseite und entfernt es wieder. Voraussetzung: Das Theme läuft mit `HSBI_CHECKLISTEN=true`. Der Schalter gehört in die `.env` im Wurzelordner dieses Repositorys (neben `compose.yaml`), danach `docker compose up -d bookstack`. Die `compose.yaml` dieses Repositorys setzt die Variable immer (Standard `false`), ein Eintrag in Bookstacks eigener `.env` unter `data/app/www/.env` wird deshalb ignoriert. Ist die Funktion aus, meldet das Skript `Checklisten-Prüfung FEHLER: … (ist HSBI_CHECKLISTEN aktiv?)` und endet mit Exitcode 1, die Tabelle der Zugriffsprüfung steht trotzdem darüber.

**`--nur-pruefen` schreibt auch:** Die Checklisten-Prüfung setzt und entfernt Haken und setzt kurz das Schlagwort `Checkliste`=`aus` auf der Beispielseite. Das Setzen und Entfernen des Schlagworts kann eine neue Version der Seite erzeugen. Die Prüfung räumt eigene Test-Haken zuerst auf und hinterlässt als Demo-Zustand zwei Haken von Jo WHK (Punkte „Beamer im Audimax aufbauen“ und „Kabel prüfen“). Ein zweiter Lauf ist deshalb gefahrlos.

**Handgriff, den die API nicht kann:** Als Admin `Infotag – Vorlage (Beispiel)` öffnen, im Seitenmenü *Als Vorlage markieren* wählen und im Buch `Veranstaltungen (Beispiel)` unter *Bearbeiten* diese Seite als *Standardvorlage* setzen. Eine neue Seite im Buch hat dann dieselben Aufgaben, aber keine Haken.

## Tests

```bash
python3 -m unittest -v
```
