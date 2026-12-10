# HSBI Bookstack – Fachbereich Gestaltung

Wiki und Werkstatt-Hilfeportal des Fachbereichs Gestaltung, auf Basis von [Bookstack](https://www.bookstackapp.com/). Es löst das bisherige QuickHelp-Portal ab: Videoanleitungen und PDFs zu Maschinen und Geräten, erreichbar per QR-Code an der Maschine.

Das Repository enthält die komplette Einrichtung als Docker-Compose-Projekt:

| Teil | Zweck |
|---|---|
| **Bookstack + MariaDB** | Wiki mit Regalen, Büchern, Kapiteln und Seiten; Suche, Versionen, Rechte |
| **Theme `hsbi-fb1`** | Corporate Design der HSBI für den FB Gestaltung (CD-Manual 2023-04, Kap. 19) |
| **Galerie** (im Theme) | Video- und PDF-Anhänge einer Seite als Kacheln mit Player (ersetzt die QuickHelp-Galerie) |
| **QR-Etiketten** (im Theme) | QR-Code je Seite und druckfertiges Etikett 62 × 62 mm (Brother QL-820NWB, DK-22205) |
| **Checklisten** (im Theme, optional) | Aufgabenlisten in Seiten lassen sich abhaken, mit Name und Zeit; per Schalter `HSBI_CHECKLISTEN` aktivierbar |
| **Dienst `transcoder`** | Wandelt hochgeladene Videos automatisch in web-optimierte MP4 um (ersetzt den QuickHelp-Cronjob) |
| **Dienst `hsbi-abgleich`** | Meldet, wenn sich eine im Wiki verlinkte hsbi.de-Seite ändert (optional) |

---

## Inhalt

1. [Voraussetzungen](#voraussetzungen)
2. [Einrichtung](#einrichtung)
3. [Video-Konverter einrichten](#video-konverter-einrichten)
4. [HSBI-Abgleich](#hsbi-abgleich)
5. [Erste Schritte in Bookstack](#erste-schritte-in-bookstack)
6. [Funktionen im Überblick](#funktionen-im-überblick)
7. [Betrieb](#betrieb)
8. [Konfiguration](#konfiguration)
9. [Aufbau des Repositorys](#aufbau-des-repositorys)
10. [Sicherheit und Lizenzen](#sicherheit-und-lizenzen)
11. [Lizenz](#lizenz)
12. [Fehlerbehebung](#fehlerbehebung)

---

## Voraussetzungen

- Linux-Server mit **Docker Engine** und **Docker Compose v2.24 oder neuer** (`docker compose version`)
- Reverse Proxy mit HTTPS vor Bookstack (z. B. nginx, Traefik, Caddy). Der Container selbst spricht nur HTTP.
- Ein fester, öffentlicher Hostname für das Wiki. Er landet in jedem gedruckten QR-Etikett und sollte sich später nicht mehr ändern.
- Speicherplatz für Videos: grob die Summe aller Videos plus Reserve. Bei der Umwandlung braucht der Konverter kurzzeitig zusätzlich die doppelte Größe des gerade bearbeiteten Videos.
- Das **HSBI-Corporate-Design-Paket** mit `Hausschrift/HSBI_Lausanne_OTFs.zip` und `Logos/HSBI-Logos-FB1.zip`. Schrift und Logo sind lizenziert und deshalb nicht im Repository.
- `unzip` auf dem Server (nur für das Einspielen der CD-Dateien)

## Einrichtung

Alle Befehle im Wurzelverzeichnis des Repositorys ausführen.

### 1. Repository holen

```bash
git clone <REPO-URL> hsbi-bookstack
cd hsbi-bookstack
```

### 2. Konfiguration anlegen

```bash
cp .env.example .env
chmod 600 .env
```

In `.env` eintragen:

- `APP_URL`: die öffentliche Adresse, z. B. `https://wiki.example.org`. Ohne abschließenden Schrägstrich.
- `DB_PASSWORD` und `DB_ROOT_PASSWORD`: zwei lange Zufallswerte, z. B. mit `openssl rand -base64 32`.
- `APP_KEY`: einmalig erzeugen und danach **nie mehr ändern**, sonst sind verschlüsselte Daten unlesbar. Erzeugt wird er so:

```bash
docker run --rm --entrypoint /bin/bash lscr.io/linuxserver/bookstack:v26.09.3-ls302 appkey
```

Die Ausgabe (`base64:…`) vollständig als `APP_KEY` übernehmen.

### 3. Corporate-Design-Dateien einspielen

```bash
scripts/install-cd-assets.sh /pfad/zum/Corporate-Design-Ordner
```

Das Skript kopiert die Schrift „HSBI Lausanne“ (Schnitte 300 und 600, jeweils auch kursiv) und das FB1-Logo (schwarz und weiß) ins Theme. Ohne diese Dateien läuft Bookstack trotzdem, zeigt dann aber Arial und kein Logo.

### 4. Starten

```bash
docker compose up -d
docker compose logs -f bookstack
```

Beim ersten Start richtet Bookstack die Datenbank ein. Das dauert ein bis zwei Minuten. Fertig ist es, wenn das Log keine Migrationen mehr zeigt und `http://<server>:8081` die Anmeldeseite liefert.

Danach den Reverse Proxy auf `HTTP_PORT` (Standard 8081) zeigen lassen. Die Adresse muss genau der `APP_URL` entsprechen.

### 5. Ersten Admin absichern

Bookstack legt beim ersten Start den Benutzer **`admin@admin.com`** mit dem Passwort **`password`** an.

1. Sofort anmelden.
2. Oben rechts das Profilmenü öffnen, dann *Mein Account*.
3. E-Mail-Adresse und Passwort ändern.

## Video-Konverter einrichten

Der Konverter braucht ein eigenes Bookstack-Dienstkonto mit API-Token. Das Skript legt beides an, schreibt das Token nach `transcoder/transcoder.env` (Dateirechte 600) und gibt es nicht aus:

```bash
scripts/create-transcoder-account.sh
docker compose --profile transcoder up -d --build transcoder
docker compose logs -f transcoder
```

Im Log erscheint `Video-Konverter gestartet …`, danach alle 15 Minuten ein Durchlauf.

Das Dienstkonto heißt **Video-Konverter** (`video-konverter@bookstack.local`) und hat die Rolle **Dienstkonto Video-Konverter**. Die Rolle darf nur das Nötige:

- die API nutzen,
- Bücher, Kapitel und Seiten ansehen,
- Seiten bearbeiten,
- Anhänge anlegen, ändern und löschen.

Eine Anmeldung über die Oberfläche ist für dieses Konto nicht vorgesehen.

Ein erneuter Aufruf von `create-transcoder-account.sh` stellt ein neues Token aus. Alte Tokens danach in Bookstack löschen: *Einstellungen → Benutzer → Video-Konverter → API-Tokens*.

## HSBI-Abgleich

Optional. Das Wiki verlinkt auf hsbi.de, statt Inhalte zu kopieren. Der Dienst prüft die Seiten, die mit dem Schlagwort `HSBI-Quelle` (Wert: die Adresse) markiert sind, und legt bei einer Änderung im Buch **Wiki-Pflege** eine Prüfseite „HSBI-Änderung: …“ mit Status `offen` an. Es wird nichts automatisch übernommen. Details stehen in `scripts/hsbi-abgleich/LIESMICH.md`.

**Einrichten.** Konto, Rolle und Token lassen sich nicht per Skript anlegen, die Bookstack-API kann keine Tokens erstellen. Als Admin von Hand:

1. Rolle **Dienstkonto HSBI-Abgleich** mit dem Recht *API nutzen* anlegen. Wer das Demo-Wiki-Skript laufen lässt, bekommt Rolle und Rechte dort schon angelegt.
2. Benutzer mit dieser Rolle anlegen (keine weitere Rolle nötig). Das Konto muss Seiten mit dem Schlagwort lesen dürfen (z. B. Personalangelegenheiten) und im Buch Wiki-Pflege Seiten anlegen und ändern dürfen. Das Buch Zugangsdaten bekommt es nicht.
3. Unter *Profil → API-Tokens* des Kontos ein Token erzeugen.
4. Konfiguration anlegen und Token eintragen:

   ```bash
   cp scripts/hsbi-abgleich/abgleich.env.example scripts/hsbi-abgleich/abgleich.env
   chmod 600 scripts/hsbi-abgleich/abgleich.env
   mkdir -p data/abgleich
   ```

   In `abgleich.env` `BOOKSTACK_TOKEN_ID` und `BOOKSTACK_TOKEN_SECRET` setzen, `BOOKSTACK_PUBLIC_URL` auf die öffentliche Adresse stellen. `data/abgleich` muss für uid 1000 beschreibbar sein, dort liegt die Statusdatei.

**Starten.** Erst ein Probelauf ohne Schreibzugriff, dann der Dienst:

```bash
docker compose --profile abgleich run --rm hsbi-abgleich python3 /app/abgleich.py --dry-run
docker compose --profile abgleich up -d --build hsbi-abgleich
docker compose logs -f hsbi-abgleich
```

Der Dienst läuft einmal täglich (`INTERVAL`, Standard 86400 Sekunden). Der erste Lauf speichert nur den Ausgangsstand.

**Freigabe.** Ein Editor sieht die Prüfseite im Buch Wiki-Pflege, schaut die Quelle an, passt bei Bedarf die Kurzinfo im Wiki an und setzt am Prüfauftrag das Schlagwort `Status` auf `erledigt`. Der aktuelle Text gilt dann als neuer Ausgangsstand. Mails verschickt Bookstack nur, wenn `MAIL_*` gesetzt ist und die Editoren das Buch Wiki-Pflege beobachten.

## Erste Schritte in Bookstack

Diese Einstellungen gehören zur Einrichtung. Sie lassen sich nicht per Datei vorgeben, man setzt sie als Admin unter *Einstellungen*:

| Wo | Was | Warum |
|---|---|---|
| *Einstellungen → Funktionen & Sicherheit* | **Öffentlichen Zugriff gewähren** einschalten, dann *Einstellungen speichern* | Wer einen QR-Code an einer Maschine scannt, soll die Anleitung ohne Login sehen. Ist das aus, landet er auf der Anmeldeseite. |
| *Einstellungen → Rollen → Public* | Nur Leserechte vergeben | Gäste dürfen lesen, sonst nichts. |
| *Einstellungen → Rollen → Editor* | Bei **Anhänge** Erstellen, Bearbeiten und Löschen auf *Alle* setzen, bei **Kommentare** Erstellen auf *Alle* und Bearbeiten/Löschen auf *Eigene*, dann *Rolle speichern* | Ohne diesen Schritt können Editoren in Bookstack keine Videos und PDFs hochladen und nicht kommentieren. In der Standardrolle fehlen diese Rechte. |
| *Einstellungen → Benutzer* | Konten für Werkstattleitung und SHKs mit der Rolle **Editor** anlegen | Ersetzt das gemeinsame QuickHelp-Passwort. Jeder bekommt einen eigenen Zugang. |
| *Einstellungen → Personalisierung* | Anwendungsname, z. B. „Werkstatt-Wiki“ | Erscheint im Kopf neben dem Logo. Beim Standardnamen „BookStack“ wird kein Name angezeigt. |

Die Farb- und Logo-Einstellungen unter *Personalisierung* haben keine Wirkung, solange das Theme aktiv ist. Farben, Schrift und Logo kommen aus dem Theme.

## Funktionen im Überblick

### Corporate Design

- **Farben:** Schwarz auf Weiß mit der Akzentfarbe HSBI Sand `#d7d2c3`. Hover und aktive Zustände in `#5c4d3d` bzw. `#856b47`.
- **Schrift:** HSBI Lausanne, Fließtext 16 px. Die Überschriften folgen der Größenreihe aus dem CD-Manual (34/21/20/18,5 px).
- **Kopfbereich:** weiß, mit FB1-Logo und schwarzer Trennlinie.
- **Flächen und Buttons:** flach, ohne Schatten und ohne runde Ecken. Primär-Buttons sind sandfarben, sekundäre weiß mit schwarzem Rahmen.
- **Dark Mode** wird unterstützt (weißes Logo, Sand als Akzent).
- **Editor:** Auch im WYSIWYG-Editor erscheinen Texte schon im CD.

### Galerie (Videos und Dokumente)

- **Anzeige:** Unter dem Text jeder Seite erscheinen deren Video- und PDF-Anhänge als Kacheln, aufgeteilt in „Videos“ und „Dokumente“.
- **Videos:** Ein Klick öffnet einen Player über der Seite. Das Vorschaubild erzeugt der Browser selbst, es werden keine Dateien gespeichert.
- **PDFs:** Ein Klick öffnet das Dokument im PDF-Viewer des Browsers.
- **Formate:** mp4, m4v, webm, mov und pdf. Andere Dateien stehen nur in der Anhangliste rechts.
- **Reihenfolge:** wie die Anhänge sortiert sind, also per Drag & Drop im Editor.
- **Status:** Admins und Editoren sehen auf jeder Videokachel „Web-optimiert“ oder „Noch nicht optimiert“. Gäste sehen das nicht.
- **Abschalten** für eine einzelne Seite: Tag `Galerie` mit Wert `aus`.
- **Wo sie erscheint:** nur in der normalen Seitenansicht. In Export, Druck und Versionsvergleich ist sie nicht enthalten.

### QR-Etiketten

Rechts auf jeder Seite steht der Block **QR-Etikett**, sichtbar nur für Nutzer mit Bearbeitungsrecht.

- **Inhalt:** Der QR-Code verweist auf den festen Link `/link/<Seiten-ID>`. Er bleibt gültig, wenn die Seite umbenannt oder verschoben wird.
- **„Etikett drucken (62 × 62 mm)“** öffnet eine Druckvorlage mit Seitentitel, QR-Code und Buchname. Im Druckdialog wählen: Papier 62 × 62 mm, Skalierung 100 %, keine Ränder.
- **„QR-Code als SVG“** lädt den Code als Vektorgrafik herunter, z. B. für Plakate.

Die Adresse im QR-Code kommt aus `APP_URL`. Etiketten deshalb erst drucken, wenn die endgültige Adresse feststeht.

### Interaktive Checklisten (optional)

Aufgabenlisten, die im Editor als Aufgabenliste (Kontrollkästchen) angelegt sind, lassen sich auf der Seite abhaken. Neben dem Punkt erscheinen Name und Zeit der Person, die ihn abgehakt hat. Gedacht ist das z. B. für den Aufbau bei Veranstaltungen. Die Funktion ist standardmäßig **aus** (siehe [Konfiguration](#konfiguration)).

- **Wer abhaken darf:** Wer die Seite sehen kann **und** in der Rolle das Recht *Kommentare erstellen* hat. Das Recht gilt für die ganze Rolle, wer abhaken darf, darf also auch kommentieren. Alle anderen sehen die Haken nur. Gäste (nicht angemeldet) können nie abhaken, auch wenn die Rolle *Public* *Kommentare erstellen* hat. Sie teilen sich ein Konto, ein Haken ließe sich keiner Person zuordnen.
- **Wer einen Haken entfernen darf:** die Person, die ihn gesetzt hat, und jeder mit Bearbeitungsrecht an der Seite.
- **Ablage:** Die Haken stehen nicht in der Seite, sondern in der Tabelle `hsbi_checklist_ticks` in der Bookstack-Datenbank. Die Tabelle wird beim ersten Abhaken angelegt, ohne Bookstack-Migration, und ist im normalen Datenbank-Dump enthalten. Beim normalen Löschen einer Seite bleiben die Haken erhalten, sie kommen mit, wenn die Seite aus dem Papierkorb wiederhergestellt wird. Erst beim endgültigen Löschen (Papierkorb leeren) werden die Haken der Seite aus der Tabelle entfernt.
- **Ein Punkt ist sein Text:** Ein Punkt wird über seinen Wortlaut erkannt, bei Unterpunkten zusammen mit dem Wortlaut der übergeordneten Punkte. Wird er (oder ein übergeordneter Punkt) umformuliert, ist der Haken weg und der Punkt wieder offen. Punkte mit unterschiedlichem Wortlaut dürfen umsortiert werden. **Ausnahme gleicher Wortlaut:** Stehen mehrere Punkte mit demselben Text auf derselben Ebene unter demselben übergeordneten Punkt (bzw. mehrfach auf oberster Ebene), unterscheidet sie nur ihre Reihenfolge. Ein Haken folgt dann der Position: Wird der erste von zwei gleichen Punkten gelöscht oder werden sie vertauscht, steht der Haken beim anderen.
- **Eingebundene Seiten:** Steht der Text eines Punktes auch in einer per `{{@…}}` eingebundenen Seite, ist der Punkt nicht abhakbar. So landet kein Haken beim falschen Punkt.
- **Neue Checkliste je Veranstaltung:** über eine Bookstack-Seitenvorlage. Eine Seite, die aus einer Vorlage entsteht, startet ohne Haken. Im Editor gespeicherte Haken werden ignoriert.
- **Export:** PDF, HTML und Text enthalten die Haken mit Name und Zeit, der Markdown-Export nicht. Auch der ZIP-Export (für den Import in ein anderes Wiki) und das Feld `html` beim Lesen einer Seite über die API enthalten keine Haken. Die Versionsansicht zeigt keine Haken.
- **Abschalten für eine Seite:** Schlagwort `Checkliste` mit dem Wert `aus`.

### Zugangsdaten im Wiki

Passwörter gehören bewusst ins Wiki, aber nur ins geschützte Buch **Zugangsdaten** (Regal Organisation). Alle Konten mit Zugriff haben Zwei-Faktor-Anmeldung.

- **Wer es sieht:** nur Konten mit der Rolle **Zugangsdaten** und Admins. Editoren, der Video-Konverter und das Dienstkonto HSBI-Abgleich sehen es nicht. Die Rolle hat sonst keine Rechte.
- **Regeln** (stehen auch in der Seite „Regeln für Zugangsdaten“): Nach einem Passwortwechsel die alte Version im Versionsverlauf löschen. Nichts exportieren, ausdrucken oder als Screenshot weitergeben. Wer ausscheidet, verliert die Rolle.
- **Bekannte Restrisiken:** Alte Versionen enthalten alte Passwörter, bis sie gelöscht sind. Admins sehen alles. Die Datenbank und ihre Dumps sind nicht verschlüsselt, Passwörter stehen darin im Klartext. Datensicherungen deshalb schützen.

### Video-Konverter

Alle 15 Minuten läuft ein Durchlauf:

1. **Suchen:** Video-Anhänge (mp4, mov, m4v, avi, mkv), die seit mindestens 15 Minuten unverändert sind.
2. **Umwandeln:** in H.264/AAC mit „faststart“. Das Profil ist aus QuickHelp übernommen: CRF 23, preset medium, AAC 128 kbit/s.
3. **Ersetzen:** Der Anhang wird über die Bookstack-API ersetzt und heißt danach `Titel.web.mp4`. Anhang-ID, Reihenfolge und in Seiten eingebettete Videos bleiben erhalten. Das Original wird dabei gelöscht.
4. **Nicht doppelt umwandeln:** Fertige Dateien tragen zusätzlich die Metadaten-Markierung `comment=hsbi-web-v1`. Nur sie entscheidet, ob ein Video schon fertig ist.
5. **Fehler:** Defekte Dateien bleiben unverändert. Der Konverter merkt sie sich im Volume `transcoder-work` (`failed.json`) und versucht sie nicht in jedem Durchlauf neu. Ist Bookstack, die Datenbank oder die API nicht erreichbar, lässt er den Durchlauf aus und ändert nichts.

### Video in eine Seite einbetten

Alle Video-Anhänge erscheinen automatisch in der Galerie. Für ein Video mitten im Text:

1. Im Editor die Anhänge-Leiste öffnen (Büroklammer rechts).
2. Den Anhang in den Text ziehen. Bookstack fügt einen Player ein.

Alternativ im Quellcode-Modus (`<>`):

```html
<video controls preload="metadata" src="/attachments/ID?open=true"></video>
```

## Betrieb

### Häufige Befehle

```bash
docker compose ps                                   # Status
docker compose logs -f bookstack                    # Bookstack-Log
docker compose logs -f transcoder                   # Konverter-Log
docker compose --profile transcoder run --rm --no-deps transcoder \
    python3 /usr/local/bin/transcode.py once         # einen Konverter-Durchlauf sofort ausführen
docker compose restart bookstack                    # z. B. nach Änderungen an config/zz-hsbi.ini
```

Änderungen am Theme (`themes/hsbi-fb1/`) wirken sofort, ein Neustart ist nicht nötig. Nur wenn eine Änderung an Vorlagen (`*.blade.php`) nicht erscheint, den Vorlagen-Cache leeren:

```bash
docker compose exec bookstack php /app/www/artisan view:clear
```

### Datensicherung

Alle Daten liegen in `data/`. Gesichert werden müssen:

- **Datenbank:** am besten als Dump, nicht als Kopie der laufenden Dateien:

  ```bash
  docker compose exec -T bookstack_db sh -c 'mariadb-dump -u bookstack -p"$MYSQL_PASSWORD" --single-transaction --routines bookstack' > backup-$(date +%F).sql
  ```

- **Datenbank und Checklisten:** Die Haken der Checklisten liegen in der Tabelle `hsbi_checklist_ticks` derselben Datenbank und sind im Dump enthalten. Beim Zurückspielen eines Dumps kommen sie mit.
- **Uploads, Bilder und Anhänge:** `data/app/www/files/`, `data/app/www/images/` und `data/app/www/uploads/`
- **`.env`**, vor allem `APP_KEY`, `transcoder/transcoder.env` und `scripts/hsbi-abgleich/abgleich.env`
- **`data/abgleich/`** (Statusdatei des HSBI-Abgleichs; ohne sie wird der Ausgangsstand neu gespeichert)

Zum Wiederherstellen: Repository und `.env` bereitstellen, die Dateien zurückkopieren, Bookstack starten und den Dump einspielen:

```bash
docker compose exec -T bookstack_db sh -c 'mariadb -u bookstack -p"$MYSQL_PASSWORD" bookstack' < backup.sql
```

### Updates

Die Images sind bewusst auf die getesteten Versionen festgelegt, `BOOKSTACK_VERSION` und `MARIADB_VERSION` in `compose.yaml` bzw. `.env`. Vorgehen bei einem Update:

1. Datensicherung machen (siehe oben).
2. Release Notes von Bookstack lesen, vor allem die Abschnitte zu Themes und View-Blocks. Das Theme hängt sich an `pages.parts.page-display`, `layouts.parts.custom-styles`, `layouts.parts.header-logo` und an die View-Blocks der Seitenansicht.
3. Die neue Version in `.env` eintragen (`BOOKSTACK_VERSION=…`) und starten:

   ```bash
   docker compose pull bookstack && docker compose up -d bookstack
   ```

4. Kurz prüfen:
   - Kopfbereich mit Logo,
   - eine Seite mit Galerie und Player,
   - der QR-Etikett-Block,
   - der Editor.

## Konfiguration

### `.env`

| Variable | Pflicht | Bedeutung |
|---|---|---|
| `APP_URL` | ja | Öffentliche Adresse, ohne `/` am Ende. Steht in allen QR-Codes. |
| `APP_KEY` | ja | Laravel-Schlüssel (`base64:…`), einmalig erzeugen, nie ändern |
| `DB_PASSWORD` | ja | Passwort des Datenbankbenutzers `bookstack` |
| `DB_ROOT_PASSWORD` | ja | Root-Passwort von MariaDB |
| `HTTP_PORT` | nein | Port auf dem Host, Standard `8081` |
| `TZ`, `PUID`, `PGID` | nein | Zeitzone und Benutzer-/Gruppen-ID für die Dateien in `data/` |
| `BOOKSTACK_VERSION`, `MARIADB_VERSION` | nein | Image-Versionen (siehe Updates) |
| `HSBI_CHECKLISTEN` | nein | `true` schaltet die interaktiven Checklisten ein, Standard `false` (siehe unten) |

**`HSBI_CHECKLISTEN`:** Bei `false` oder fehlender Variable legt das Theme keine Tabelle und keine Routen an, Ansicht und Export bleiben unverändert. Mit `true` und `docker compose up -d bookstack` ist die Funktion aktiv, die Tabelle `hsbi_checklist_ticks` entsteht beim ersten Abhaken. Ausnahme: Der Theme-Test `scripts/theme-test.sh --app tests/theme/ChecklistenStoreTest.php` legt die Tabelle in der Datenbank an, gegen die er läuft, auch wenn der Schalter aus ist. Rechte, Ablage und Export stehen unter [Interaktive Checklisten](#interaktive-checklisten-optional).

> **Achtung `config:cache`:** Das Theme liest den Schalter mit `env()`. Wer im Container `php artisan config:cache` ausführt, bekommt von `env()` danach nur noch `null`. Die Checklisten schalten sich dann **stillschweigend ab**, ohne Fehlermeldung. Den Cache mit `php artisan config:clear` leeren und den Container neu starten.

### Fest in `compose.yaml`

| Einstellung | Wert | Bedeutung |
|---|---|---|
| `APP_THEME` | `hsbi-fb1` | aktiviert das Theme |
| `APP_LANG` | `de` | Oberfläche auf Deutsch |
| `FILE_UPLOAD_SIZE_LIMIT` | `2048` | maximale Uploadgröße in MB, muss zu `config/zz-hsbi.ini` passen |

### `transcoder/transcoder.env`

Wird von `scripts/create-transcoder-account.sh` angelegt. Optional lassen sich ergänzen:

| Variable | Standard | Bedeutung |
|---|---|---|
| `INTERVAL_SECONDS` | `900` | Abstand zwischen zwei Durchläufen |
| `MIN_AGE_MINUTES` | `15` | Nur Anhänge umwandeln, die so lange unverändert sind |
| `VIDEO_EXTENSIONS` | `mp4,mov,m4v,avi,mkv` | Welche Anhänge umgewandelt werden |

### Uploadgröße ändern

Diese drei Stellen müssen zusammenpassen:

1. `FILE_UPLOAD_SIZE_LIMIT` in `compose.yaml` (Angabe in MB)
2. `upload_max_filesize` und `post_max_size` in `config/zz-hsbi.ini`
3. das Uploadlimit des Reverse Proxys, z. B. bei nginx `client_max_body_size`

Danach `docker compose up -d bookstack` ausführen.

## Aufbau des Repositorys

```
compose.yaml                 Dienste: bookstack, bookstack_db, transcoder (Profil "transcoder"), hsbi-abgleich (Profil "abgleich")
.env.example                 Vorlage für .env (Geheimnisse, Adresse, Port)
config/zz-hsbi.ini         PHP-Einstellungen (Uploadgröße)
themes/hsbi-fb1/             Bookstack-Theme
  functions.php              QR-Routen, Galerie-Logik, View-Block "QR-Etikett", lädt lib/ bei HSBI_CHECKLISTEN=true
  lib/                       Checklisten: Routen, Speicher (Tabelle hsbi_checklist_ticks), HTML-Einfügung
  layouts/parts/             Overrides: Farben/Schrift/Stylesheet, Logo im Kopf
  hsbi/                      Eigene Vorlagen: Galerie, QR-Block, QR-Etikett, Checklisten
  icons/print.svg            Zusätzliches Icon
  public/hsbi.css            Stylesheet (CD, Galerie, QR-Block)
  public/fonts/, public/img/ CD-Dateien (nicht im Repo, per Skript installiert)
transcoder/                  Video-Konverter (Dockerfile, transcode.py, Env-Vorlage)
scripts/
  install-cd-assets.sh       Schrift und Logo aus dem CD-Paket ins Theme kopieren
  create-transcoder-account.sh / .php
                             Dienstkonto und API-Token für den Konverter anlegen
  hsbi-abgleich/             Änderungsüberwachung für hsbi.de-Links (siehe LIESMICH.md)
  demo-wiki/                 Demo-Gerüst mit Beispielinhalten per API anlegen/prüfen (siehe LIESMICH.md)
LICENSE                      MIT-Lizenz
data/                        Laufzeitdaten (nicht im Repo)
```

## Sicherheit und Lizenzen

- **Nicht ins Repository gehören** `.env`, `transcoder/transcoder.env`, `scripts/hsbi-abgleich/abgleich.env` und `data/`. Die `.gitignore` schließt sie aus.
- **Schrift und Logo:** „HSBI Lausanne“ und die HSBI-Logos sind lizenziert bzw. markenrechtlich geschützt und deshalb ebenfalls nicht im Repository. Bookstack liefert die Schriftdateien unter `/theme/hsbi-fb1/fonts/` ohne Login aus, weil Browser sie auch auf öffentlichen Seiten laden müssen. Vor dem öffentlichen Betrieb klären, ob die Schriftlizenz die Nutzung als Webfont erlaubt.
- **Rechte:** Das Dienstkonto des Konverters hat nur API-, Lese-, Seitenbearbeitungs- und Anhangrechte.
- **Zugriff des Konverters:** Er liest die Upload-Dateien nur (`:ro`) und schreibt ausschließlich über die Bookstack-API.
- **Content Security Policy:** Das Theme nutzt die von Bookstack vorgegebene CSP. Eigene Skripte laufen mit Nonce, Inline-Event-Handler gibt es nicht.

## Lizenz

Der Code dieses Repositorys steht unter der [MIT-Lizenz](LICENSE). Das umfasst Theme, Skripte, Konverter und Konfiguration.

Nicht darunter fallen:

- **Bookstack** selbst: eigene MIT-Lizenz, siehe [bookstackapp.com](https://www.bookstackapp.com/).
- **Docker-Images:** jeweils eigene Lizenzen.
- **HSBI-Corporate-Design-Dateien:** die Schrift „HSBI Lausanne“ und die Logos. Sie sind nicht im Repository enthalten, und ihre Nutzung richtet sich nach den Vorgaben der Hochschule Bielefeld.

## Fehlerbehebung

| Problem | Ursache / Lösung |
|---|---|
| Arial statt HSBI Lausanne, kein Logo | `scripts/install-cd-assets.sh` wurde nicht ausgeführt, oder die Dateien fehlen in `themes/hsbi-fb1/public/fonts` bzw. `img` |
| Theme wirkt gar nicht | `APP_THEME=hsbi-fb1` gesetzt? Ist `themes/hsbi-fb1` gemountet? Prüfen mit `docker compose exec bookstack ls /app/www/themes/hsbi-fb1` |
| Gescannter QR-Code führt zur Anmeldung | Öffentlicher Zugriff ist nicht eingeschaltet (siehe *Erste Schritte*) |
| QR-Code zeigt auf `localhost` oder eine alte Adresse | `APP_URL` in `.env` korrigieren, `docker compose up -d bookstack` ausführen, Etiketten neu drucken |
| Upload großer Videos bricht ab | Uploadlimits prüfen (siehe *Uploadgröße ändern*), auch das Timeout des Reverse Proxys |
| Konverter meldet „Bookstack-API nicht erreichbar oder Token ungültig“ | `transcoder/transcoder.env` fehlt oder das Token wurde gelöscht. `scripts/create-transcoder-account.sh` erneut ausführen und `docker compose --profile transcoder up -d transcoder` |
| Video bleibt „Noch nicht optimiert“ | Ist der Upload jünger als 15 Minuten, ist das normal. Sonst `docker compose logs transcoder` prüfen. Defekte Dateien stehen in `failed.json` im Volume `transcoder-work`. |
| Konverter schreibt nichts nach `/work` | Das Volume `transcoder-work` nicht durch einen Ordner-Mount ersetzen. Der Container läuft als uid 1000. |
