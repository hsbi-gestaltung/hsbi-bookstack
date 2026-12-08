# Interaktive Checklisten (z. B. Infotage)

Stand: 08.12.2026 · Status: freigegeben (08.12.2026)

## Wozu

Infotage und ähnliche Events des FB Gestaltung sollen im Wiki organisiert werden statt auf Zetteln oder in Tabellen. Pro Event gibt es eine Checkliste. Gewünschter Ablauf:

1. Eine Person legt die Checkliste mit ihren Punkten an.
2. Personen mit Bearbeitungsrecht können die Liste ansehen und ändern.
3. Personen, die die Seite **nur lesen** dürfen, können trotzdem Punkte abhaken. Am Haken stehen automatisch **Name** und **Zeitpunkt**.

Ein Haken gehört zum **Punkt**: Hakt eine Person „Beamer aufbauen“ ab, ist der Punkt für alle erledigt.

Bookstack kann Aufgabenlisten (Checkboxen) schon darstellen, in der Ansicht sind sie aber nur Anzeige. Abhaken ginge nur über „Bearbeiten“, also nicht für Lesende, und jeder Haken wäre eine neue Seitenversion. Deshalb eine Erweiterung im Theme.

## Ziele

- Aufgabenlisten auf einer Seite sind in der normalen Seitenansicht anklickbar für alle, die abhaken dürfen.
- Ein gesetzter Haken zeigt Name und Zeitpunkt, z. B. „Anna M., 12.03.2027, 09:41“.
- Haken stehen auch in den **Exporten** PDF, HTML und reiner Text, beim Export einer Seite, eines Kapitels und eines ganzen Buchs. Der Markdown-Export enthält keine Haken (siehe Rahmenbedingungen).
- Die Seite selbst wird beim Abhaken nicht verändert: keine neue Version, kein Konflikt mit jemandem, der die Liste gleichzeitig bearbeitet.
- Neue Checkliste pro Event über die vorhandene Vorlagen-Funktion von Bookstack. Eine aus einer Vorlage erzeugte Seite startet ohne Haken.
- Auf dem Handy gut bedienbar, weil am Infotag viele unterwegs abhaken.
- Zwei neue Rollen **Angestellte** und **Lehrende** im Demo-Wiki, mit je einem Demo-Konto, damit sich der Ablauf mit drei Personen vorführen lässt.

## Nicht-Ziele

- Keine Haken pro Person (jeder bestätigt einzeln). Ein Haken gilt für den Punkt.
- Keine Live-Aktualisierung zwischen gleichzeitig geöffneten Browsern. Wer die Seite neu lädt, sieht den aktuellen Stand.
- Keine Fälligkeiten, Zuständigkeiten, Erinnerungen oder Benachrichtigungen.
- Keine Haken in alten Seitenversionen (Versionsansicht zeigt die Liste wie gespeichert).
- Keine Änderung am Bookstack-Kern, nur Theme (`themes/hsbi-fb1`).
- Keine Regal- und Buchrechte für die neuen Rollen: welche Regale Angestellte und Lehrende sehen, legt der Admin selbst fest.
- Keine Übertragung in die Produktivinstanz (eigenes Thema, wie beim Demo-Wiki).

## Anti-Ziele (wäre ein Fehlschlag, auch wenn es technisch läuft)

- Jemand kann abhaken, der die Seite nicht sehen darf, oder Haken einer Seite auslesen, die er nicht sehen darf (auch nicht über die neue Adresse zum Abhaken).
- Abhaken verändert den Seiteninhalt oder erzeugt Seitenversionen.
- Ein Haken hängt nach dem Umformulieren eines Punkts an einem falschen Punkt.
- Der PDF-Export zeigt leere Kästchen, obwohl Punkte abgehakt sind.
- Ein Bookstack-Update macht gespeicherte Haken unlesbar oder löscht sie.

## Rahmenbedingungen

- Bookstack **v26.09.3**, Theme `hsbi-fb1`. Das Theme registriert schon eigene Adressen (`ROUTES_REGISTER_WEB_AUTH`, QR-Etikett) und hängt sich in die Seitenansicht (`THEME_REGISTER_VIEWS`, Galerie). Die Checklisten folgen diesem Muster.
- **Wer abhaken darf (entschieden):** Wer die Seite **sehen** kann **und** das Rollenrecht **„Kommentare erstellen“** (`comment-create-all`) hat. Das Recht gilt in Bookstack rollenweit, nicht pro Seite. Für welches Event jemand abhaken kann, regelt also die **Sichtbarkeit** der Seite oder des Buchs. Derzeit hat nur Admin dieses Recht; SHK, WHK, Aushilfe, Angestellte und Lehrende bekommen es (Nebenwirkung: sie können dann auch überall kommentieren, wo sie lesen dürfen; so gewollt).
- **Haken entfernen:** die Person, die ihn gesetzt hat, und alle mit Bearbeitungsrecht an der Seite.
- **Haken überleben Umformulieren:** beim Planen geprüft: nicht umsetzbar, es gilt die **Rückfallebene** (unten). Ursprüngliches Ziel: Wird der Text eines Punkts geändert, bleibt der Haken am Punkt. Wird ein Punkt gelöscht, verschwindet sein Haken mit.
- **Markdown-Export (Entscheidung Claude, beim Planen geprüft):** `ExportFormatter::pageToMarkdown` nimmt das gespeicherte Markdown bzw. das gespeicherte HTML, ohne `render()`. Im Markdown-Export fehlen die Haken deshalb bei allen Seiten. Wird hingenommen und in der Anleitung erwähnt; die Export-Route im Theme zu überschreiben wäre update-anfällig. PDF ist davon nicht betroffen.
- **Export:** Bookstack ruft für Seitenansicht und die übrigen Exporte `PageContent::render()` auf, das am Ende das Theme-Ereignis `PAGE_CONTENT_POST_RENDER` auslöst (nach dem Inhalts-Cache). Dort lassen sich Haken serverseitig in das HTML schreiben, damit sie ohne JavaScript im PDF stehen.
- **Kennung der Punkte (wichtig für den Builder):** Bookstack vergibt `bkmrk-…`-IDs nur an Elemente der obersten Ebene, Überschriften und Elemente, die schon eine ID haben, **nicht** an Listenpunkte (`PageContent::updateIdsRecursively`). Eine stabile Kennung pro Aufgabenpunkt muss das Theme selbst vergeben, z. B. beim Speichern über `PAGE_CONTENT_PRE_STORE`. **Geprüft beim Planen (08.12.2026):** Der WYSIWYG-Editor (Lexical, `LexicalListItemNode`) übernimmt keine IDs von Listenpunkten, nur von ganzen Listen; der Markdown-Editor erzeugt das HTML bei jedem Speichern neu. Eine vom Theme vergebene ID überlebt also das nächste Bearbeiten nicht. **Es gilt die Rückfallebene.**
- Aufgabenlisten entstehen im WYSIWYG-Editor als `li.task-list-item` mit `<input type="checkbox" disabled>`, im Markdown-Editor aus `- [ ]` ebenfalls als `li.task-list-item`.

## Ansätze

| Ansatz | Vorteile | Nachteile |
|---|---|---|
| **A: Haken in eigener Tabelle, im Theme** (gewählt) | Lesende können abhaken, ohne Seitenrechte aufzuweichen; keine Versionsflut; kein Konflikt mit gleichzeitigem Bearbeiten | eigene Tabelle neben Bookstack; Kennung der Punkte muss das Theme selbst lösen |
| B: Haken in den Seitentext schreiben | Haken automatisch im Export, Versionen als Protokoll | jeder Haken eine neue Version; Haken können beim gleichzeitigen Bearbeiten verloren gehen; Lesende verändern Seiteninhalt |
| C: Kommentare statt Haken | sofort, ohne Code | keine Checkliste, offener Stand nicht auf einen Blick sichtbar |

Entscheidung: **A**. Die PDF-Anforderung ist über `PAGE_CONTENT_POST_RENDER` erfüllbar, damit fällt der Hauptvorteil von B weg.

Für die Abhak-Berechtigung verworfen: ein Schlagwort pro Seite (z. B. `Abhaken` = `WHK`). Feiner steuerbar, aber leicht vergessen. Gewählt wurde Kommentar-Recht plus Sichtbarkeit.

## Entwurf

### Was Nutzer:innen sehen

```
Infotag 14.03.2027 – Ablauf
☑ Beamer im Audimax aufbauen        Anna M., 14.03.2027, 08:12
☑ Flyer im Foyer auslegen           Ben K., 14.03.2027, 08:40
☐ Werkstattführung 11 Uhr: Raum aufschließen
☐ Rückmeldebögen einsammeln
```

- Wer abhaken darf: Kästchen anklickbar. Ein Klick setzt den Haken; Name und Zeit erscheinen sofort ohne Neuladen.
- Wer einen Haken entfernen darf: erneuter Klick entfernt ihn (mit kurzer Rückfrage, damit Fehlklicks auf dem Handy nichts löschen).
- Wer nur lesen darf ohne Kommentar-Recht (und Gäste): sieht Haken, Namen und Zeiten, kann nichts klicken.
- Hat jemand anderes den Punkt inzwischen schon abgehakt, bekommt man eine kurze Meldung und den aktuellen Stand statt eines Fehlers.
- Ohne JavaScript: Stand sichtbar, Abhaken nicht möglich.

### Welche Listen interaktiv werden

Alle Aufgabenlisten auf allen Seiten. Abschaltbar pro Seite mit dem Schlagwort `Checkliste` = `aus`, analog zu `Galerie` = `aus`. (Meine Entscheidung: Bookstack-Vorlagen übernehmen keine Schlagwörter auf neue Seiten, ein Einschalt-Schlagwort würde bei jedem Infotag vergessen.)

### Bestehende Seiten und gespeicherte Häkchen (Entscheidungen Claude)

- Aufgabenlisten, die schon existieren, sind sofort abhakbar (Zuordnung über den Text, keine gespeicherte Kennung nötig). Gespeicherte Inhalte werden nie umgeschrieben.
- Maßgeblich ist nur die Haken-Tabelle. Ein im Editor gespeichertes `[x]` bzw. `checked` wird in Ansicht und Export ignoriert und als offen dargestellt, solange niemand den Punkt abgehakt hat. So startet eine aus einer Vorlage erzeugte Seite sicher leer.

### Ein- und Ausschalten (Entscheidung Claude)

Das Theme ist auch das der Produktivinstanz. Die Funktion ist deshalb über eine Umgebungsvariable schaltbar (z. B. `HSBI_CHECKLISTEN=true` in `.env`), Voreinstellung **aus**. Ausgeschaltet: keine Tabelle, keine Änderung an Ansicht oder Export.

### Daten

Eine Tabelle, z. B. `hsbi_checklist_ticks`: Seite, Kennung des Punkts, Benutzer, Zeitpunkt; höchstens ein Haken pro Punkt. Angezeigt wird der aktuelle Name des Kontos; gibt es das Konto nicht mehr, „ehemaliges Konto“.

Die Tabelle liegt in der Bookstack-Datenbank und ist damit in der vorhandenen Datenbanksicherung enthalten.

### Rollen im Demo-Wiki

Das Demo-Skript (`scripts/demo-wiki/`) legt zusätzlich an:

| Rolle | Rollenrechte | Regal-/Buchrechte |
|---|---|---|
| **Angestellte** | Kommentare erstellen; Inhalte anlegen und bearbeiten dort, wo Buchrechte es erlauben (wie Editor) | setzt der Admin selbst |
| **Lehrende** | gleiche Rollenrechte wie Angestellte | setzt der Admin selbst, teils andere Regale als Angestellte |

Außerdem bekommen **SHK, WHK, Aushilfe** das Recht „Kommentare erstellen“. Je ein Demo-Konto für Angestellte und Lehrende, erkennbar als Beispiel benannt. Dazu eine Beispiel-Checkliste „Infotag (Beispiel)“ als Vorlage und eine daraus erzeugte Seite mit einigen Haken. Ort (Entscheidung Claude): ein eigenes Demo-Buch „Veranstaltungen (Beispiel)“ im Regal Organisation. Nur für dieses Buch setzt das Skript Rechte: Angestellte und Lehrende sehen und bearbeiten, WHK sieht. Alle übrigen Regal- und Buchrechte der neuen Rollen setzt der Admin selbst.

Vorführung mit drei Demo-Konten: **Angestellte** legt die Checkliste aus der Vorlage an, **Lehrende** ergänzt einen Punkt, **WHK** hakt ab (nur Leserecht, aber Kommentar-Recht).

### Rückfallebene Kennung

Falls eine vom Theme vergebene ID beim Bearbeiten nicht erhalten bleibt: Punkte über ihren normalisierten Text (plus Position bei gleichem Text) zuordnen. Dann geht ein Haken beim Umformulieren verloren, landet aber nie an einem falschen Punkt. **Vorab freigegeben (08.12.2026)**; tritt der Fall ein, wird ohne Rückfrage so gebaut und das Verhalten in der Anleitung erwähnt.

## Dem Builder überlassen

- Name und Form der Tabelle, wie und wann sie angelegt wird (ohne Eingriff in Bookstack-Migrationen, update-fest).
- Adressen und Format zum Abhaken/Entfernen (CSRF-geschützt, Prüfung von Sichtbarkeit und Kommentar-Recht serverseitig bei jeder Anfrage).
- Aussehen im Theme-Stil, Datumsformat (deutsch), Rückfrage beim Entfernen.
- Aufräumen der Haken gelöschter Seiten (z. B. über `ACTIVITY_LOGGED`).
- Ob Abhaken zusätzlich im Bookstack-Prüfprotokoll erscheint.
- Darstellung im Markdown- und Text-Export (z. B. `- [x] Punkt (Anna M., 14.03.2027, 08:12)`).
- Prüfschritte: mindestens Abhaken als Lesende mit/ohne Kommentar-Recht, Zugriff auf unsichtbare Seite (403), PDF-Export von Seite und Buch, Umformulieren eines abgehakten Punkts in beiden Editoren, Vorlage → neue Seite ohne Haken.
- Kurzer Abschnitt in der Anleitung (`Tutorial/Bookstack-Anleitung.md`) und im README.
