# Interaktive Checklisten Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Aufgabenlisten auf Bookstack-Seiten werden in der Seitenansicht abhakbar (Haken mit Name und Zeit, auch in PDF/HTML/Text-Export), gesteuert über Sichtbarkeit plus Rollenrecht „Kommentare erstellen“; dazu die Demo-Rollen Angestellte und Lehrende.

**Architecture:** Theme-Erweiterung in `themes/hsbi-fb1/lib/`, nur geladen, wenn `HSBI_CHECKLISTEN=true`. Haken liegen in einer eigenen Tabelle `hsbi_checklist_ticks`; ein Punkt wird über seinen normalisierten Text plus Vorkommens-Nummer identifiziert (Rückfallebene der Spec, beim Planen als nötig bestätigt). `PAGE_CONTENT_POST_RENDER` schreibt den Stand serverseitig ins HTML (Ansicht und Exporte), ein kleines Inline-Skript in der Seitenansicht ruft zwei eigene Routen zum Setzen/Entfernen auf. Demo-Teil erweitert das bestehende Python-Skript `scripts/demo-wiki/`.

**Tech Stack:** PHP 8.5 im Bookstack-Container (v26.09.3, Laravel, `BookStack\Util\HtmlDocument`), Vanilla-JS inline mit CSP-Nonce, Python 3 nur Standardbibliothek (`unittest`) für Demo-Skript und Live-Prüfung.

**Spec:** `docs/superpowers/specs/2026-12-08-checklisten-design.md`

## Global Constraints

- Bookstack **v26.09.3**, keine Änderung am Bookstack-Kern; alles im Theme `themes/hsbi-fb1` bzw. in `scripts/demo-wiki/`.
- Funktion nur aktiv bei `HSBI_CHECKLISTEN=true` (Voreinstellung aus). Aus = keine Tabelle, keine Route, keine Änderung an Ansicht oder Export.
- Abhaken darf, wer die Seite **sehen** kann **und** `comment-create-all` hat. Entfernen darf, wer den Haken gesetzt hat, oder wer `page-update` an der Seite hat. Prüfung serverseitig bei jeder Anfrage.
- Abhaken verändert nie den Seiteninhalt und erzeugt keine Seitenversion.
- Maßgeblich ist nur die Tabelle: gespeichertes `checked` im Seiten-HTML wird beim Rendern entfernt.
- Opt-out pro Seite: Schlagwort `Checkliste` = `aus` (Vergleich wie bei `Galerie`: getrimmt, Kleinschreibung egal).
- Keine Haken in der Versionsansicht (`PageRevisionController`). Markdown-Export ohne Haken (hingenommen).
- Anzeige: `✓ <Name>, <TT.MM.JJJJ>, <HH:MM>` in Zeitzone `Europe/Berlin`; fehlt das Konto: Name `ehemaliges Konto`.
- Alle Texte für Nutzer:innen auf Deutsch; Demo-Inhalte erkennbar als Beispiel; keine Passwörter oder Tokens in Code, Wiki oder Ausgaben.
- Demo-Rollen exakt `Angestellte` und `Lehrende`; Demo-Buch exakt `Veranstaltungen (Beispiel)` im Regal `Organisation`.

## Review Focus

1. **Zwei Punkte mit gleichem Text** („Raum aufschließen“ zweimal): erwartet: eigener Haken je Punkt. → Task 1 `test_duplicate_text_gets_distinct_keys`.
2. **Verschachtelte Aufgabenliste** (Unterpunkte in einem Punkt): erwartet: Text der Unterliste zählt nicht zum Elternpunkt, Unterpunkte sind eigenständig abhakbar. → Task 1 `test_nested_items_keyed_by_own_text`.
3. **Formatierung im Punkt** (fett, Link, Umlaut, `&amp;`, doppelte Leerzeichen): erwartet: gleiche Kennung wie der schlichte Text. → Task 1 `test_formatting_does_not_change_key`.
4. **Zwei Personen haken gleichzeitig denselben Punkt ab**: erwartet: der zweite bekommt 409 mit dem bestehenden Haken, die Oberfläche zeigt ihn an statt eines Fehlers. → Task 2 `test_add_duplicate_returns_false`, Task 5 Live-Prüfung `doppelt`.
5. **Normale Listen ohne Checkbox** auf derselben Seite: erwartet: unverändert. → Task 1 `test_plain_list_untouched`.

---

## Dateien

```
themes/hsbi-fb1/
  functions.php                 + require lib/checklisten.php, wenn HSBI_CHECKLISTEN=true
  lib/checklisten_html.php      reine HTML-Logik (Kennungen, Haken einsetzen)   [Task 1]
  lib/checklisten_store.php     Tabelle + Lesen/Schreiben                        [Task 2]
  lib/checklisten.php           Hooks, Routen, Rechte                            [Task 3]
  hsbi/checklisten.blade.php    Inline-Skript + Konfiguration für die Ansicht    [Task 3]
  public/hsbi.css               + Stile .hsbi-chk-*                              [Task 3]
tests/theme/
  run.php                       Mini-Testrunner (bootet Laravel bei Bedarf)      [Task 1]
  ChecklistenHtmlTest.php                                                        [Task 1]
  ChecklistenStoreTest.php                                                       [Task 2]
scripts/theme-test.sh           kopiert Theme+Tests in den Container und startet run.php [Task 1]
scripts/demo-wiki/
  content.py                    + Rollen, Konten, Buch, Seiten                   [Task 4]
  permissions.py                + Rollenrechte, Buchrechte                       [Task 4]
  checklist_check.py            Live-Prüfung über Web-Anmeldung                  [Task 5]
  demo_wiki.py                  + Aufruf der Live-Prüfung                        [Task 5]
  tests/test_permissions.py, tests/test_content.py, tests/test_checklist_check.py
```

Lokale Instanz: Der laufende Container `bookstack-bookstack-1` (Compose im Elternordner, kein Mount des Repos) liest das Theme aus `../app-data/www/themes/hsbi-fb1` und seine Einstellungen aus `../app-data/www/.env`. Sync-Befehl (in Task 3 und 5 benutzt, aus dem Repo-Wurzelordner):

```bash
rsync -a themes/hsbi-fb1/ ../app-data/www/themes/hsbi-fb1/
```

---

### Task 1: Reine HTML-Logik + Testrunner

**Files:**
- Create: `themes/hsbi-fb1/lib/checklisten_html.php`
- Create: `tests/theme/run.php`, `tests/theme/ChecklistenHtmlTest.php`
- Create: `scripts/theme-test.sh`

**Interfaces:**
- Produces:
  - `hsbi_chk_normalize(string $text): string` – Whitespace zusammenfassen, trimmen, `mb_strtolower`.
  - `hsbi_chk_item_text(DOMElement $li): string` – Textinhalt des `li` ohne verschachtelte `ul`/`ol` und ohne `input`.
  - `hsbi_chk_task_items(DOMDocument|DOMNode $root): array<string, DOMElement>` – alle `li.task-list-item` in Dokumentreihenfolge, Schlüssel `sha1(normalize(text)) . '-' . n` (n = 0-basiertes Vorkommen dieses Texts).
  - `hsbi_chk_keys(string $html): list<string>`
  - `hsbi_chk_apply(string $html, array $ticks): string` – `$ticks`: `key => ['user_id' => int, 'name' => ?string, 'at' => DateTimeInterface]`. Für jedes Task-`li`: `data-hsbi-chk-key` setzen; erstes `input[type=checkbox]` sicherstellen (fehlt es, vorne einfügen, `disabled`); `checked` entfernen; bei Haken `checked` setzen, `data-hsbi-chk-user="<id>"` und `<span class="hsbi-chk-meta">✓ Name, TT.MM.JJJJ, HH:MM</span>` direkt hinter den eigenen Text (vor einer verschachtelten Liste) anhängen.
  - `hsbi_chk_format_meta(?string $name, DateTimeInterface $at): string`
- Testrunner: `tests/theme/run.php [--app] <TestDatei>...` lädt `/app/www/vendor/autoload.php`, mit `--app` zusätzlich `bootstrap/app.php` + Console-Kernel-Bootstrap; führt alle `test_*`-Funktionen der Dateien aus, druckt `PASS`/`FAIL name: message`, Exitcode 1 bei Fehler. Assertions: `hsbi_assert_same($expected, $actual, string $msg = '')`, `hsbi_assert_true(bool, string $msg = '')`.
- `scripts/theme-test.sh [--app] <Testdatei>...`: `docker cp themes/hsbi-fb1/lib` und `tests/theme` nach `/tmp/hsbi-test/` in `bookstack-bookstack-1`, dann `docker exec bookstack-bookstack-1 php /tmp/hsbi-test/tests/theme/run.php …`. Container-Name über `HSBI_CONTAINER` überschreibbar.

HTML parsen mit `BookStack\Util\HtmlDocument` (wie Bookstack selbst; liefert `getBodyInnerHtml()`), damit Umlaute und Fragmente so behandelt werden wie im Kern.

- [ ] **Step 1: Failing Tests schreiben** in `tests/theme/ChecklistenHtmlTest.php`:

```php
const WYSIWYG = '<ul><li class="task-list-item"><input type="checkbox" disabled="disabled" checked="checked">Beamer aufbauen</li><li class="task-list-item"><input type="checkbox" disabled="disabled">Flyer auslegen</li></ul>';
const MARKDOWN = '<ul><li class="task-list-item"><p><input disabled="" type="checkbox"> Beamer aufbauen</p></li></ul>';

function test_keys_are_stable_and_text_based() {
    $k = hsbi_chk_keys(WYSIWYG);
    hsbi_assert_same([sha1('beamer aufbauen') . '-0', sha1('flyer auslegen') . '-0'], $k);
    hsbi_assert_same([sha1('beamer aufbauen') . '-0'], hsbi_chk_keys(MARKDOWN)); // beide Editoren gleich
}
function test_duplicate_text_gets_distinct_keys() {
    $html = '<ul><li class="task-list-item"><input type="checkbox">Raum aufschließen</li><li class="task-list-item"><input type="checkbox">Raum  aufschließen </li></ul>';
    hsbi_assert_same([sha1('raum aufschließen') . '-0', sha1('raum aufschließen') . '-1'], hsbi_chk_keys($html));
}
function test_nested_items_keyed_by_own_text() {
    $html = '<ul><li class="task-list-item"><input type="checkbox">Aufbau<ul><li class="task-list-item"><input type="checkbox">Stühle</li></ul></li></ul>';
    hsbi_assert_same([sha1('aufbau') . '-0', sha1('stühle') . '-0'], hsbi_chk_keys($html));
}
function test_formatting_does_not_change_key() {
    $a = '<ul><li class="task-list-item"><input type="checkbox"><strong>Café</strong> &amp; <a href="/x">Flur</a></li></ul>';
    hsbi_assert_same([sha1('café & flur') . '-0'], hsbi_chk_keys($a));
}
function test_plain_list_untouched() {
    $html = '<ul><li>Normal</li></ul>' . WYSIWYG;
    hsbi_assert_true(str_contains(hsbi_chk_apply($html, []), '<ul><li>Normal</li></ul>'));
}
function test_stored_checked_is_cleared_without_tick() {
    $out = hsbi_chk_apply(WYSIWYG, []);
    hsbi_assert_true(!str_contains($out, 'checked'));
    hsbi_assert_true(str_contains($out, 'data-hsbi-chk-key="' . sha1('beamer aufbauen') . '-0"'));
}
function test_tick_sets_checked_and_meta() {
    $at = new DateTimeImmutable('2027-03-14 07:12:00', new DateTimeZone('UTC')); // 08:12 Berlin
    $out = hsbi_chk_apply(WYSIWYG, [sha1('flyer auslegen') . '-0' => ['user_id' => 7, 'name' => 'Jo WHK', 'at' => $at]]);
    hsbi_assert_true(str_contains($out, 'data-hsbi-chk-user="7"'));
    hsbi_assert_true(str_contains($out, '<span class="hsbi-chk-meta">✓ Jo WHK, 14.03.2027, 08:12</span>'));
    hsbi_assert_same(1, substr_count($out, 'checked'));
}
function test_missing_user_shows_former_account() {
    hsbi_assert_same('✓ ehemaliges Konto, 14.03.2027, 08:12',
        hsbi_chk_format_meta(null, new DateTimeImmutable('2027-03-14 07:12:00', new DateTimeZone('UTC'))));
}
function test_meta_goes_before_nested_list() {
    $html = '<ul><li class="task-list-item"><input type="checkbox">Aufbau<ul><li class="task-list-item"><input type="checkbox">Stühle</li></ul></li></ul>';
    $at = new DateTimeImmutable('2027-03-14 07:12:00', new DateTimeZone('UTC'));
    $out = hsbi_chk_apply($html, [sha1('aufbau') . '-0' => ['user_id' => 1, 'name' => 'A', 'at' => $at]]);
    hsbi_assert_true(strpos($out, 'hsbi-chk-meta') < strpos($out, 'Stühle'));
}
function test_meta_text_is_escaped() {
    $at = new DateTimeImmutable('2027-03-14 07:12:00', new DateTimeZone('UTC'));
    $out = hsbi_chk_apply(WYSIWYG, [sha1('flyer auslegen') . '-0' => ['user_id' => 1, 'name' => '<b>X</b>', 'at' => $at]]);
    hsbi_assert_true(!str_contains($out, '<b>X</b>'));
}
```

- [ ] **Step 2: Tests laufen lassen, Fehlschlag prüfen**

Run: `scripts/theme-test.sh tests/theme/ChecklistenHtmlTest.php`
Expected: FAIL, `Call to undefined function hsbi_chk_keys` (Runner und Skript gibt es dann schon, die Lib noch nicht).

- [ ] **Step 3: `lib/checklisten_html.php` implementieren** (Signaturen oben). Die Datei darf nur reine Funktionen enthalten, keine Bookstack-Hooks, damit der Test sie ohne App laden kann.

- [ ] **Step 4: Tests laufen lassen**

Run: `scripts/theme-test.sh tests/theme/ChecklistenHtmlTest.php`
Expected: alle `PASS`, Exitcode 0.

- [ ] **Step 5: Commit**

```bash
git add themes/hsbi-fb1/lib/checklisten_html.php tests/theme scripts/theme-test.sh
git commit -m "feat(checklisten): Kennungen und Haken-Darstellung im Seiten-HTML"
```

### Task 2: Speicher

**Files:**
- Create: `themes/hsbi-fb1/lib/checklisten_store.php`
- Test: `tests/theme/ChecklistenStoreTest.php`

**Interfaces:**
- Consumes: Testrunner aus Task 1 (`--app`).
- Produces:
  - `const HSBI_CHK_TABLE = 'hsbi_checklist_ticks';`
  - `hsbi_chk_ensure_table(): void` – legt per `Schema::create` an, wenn fehlend: `id`, `page_id` (unsigned int, Index), `item_key` (string 80), `user_id` (unsigned int), `ticked_at` (datetime, UTC), Unique `(page_id, item_key)`.
  - `hsbi_chk_ticks(int $pageId): array` – Format wie `$ticks` in Task 1 (`name` aus `users.name`, `null` wenn Konto fehlt); leeres Array, wenn Tabelle fehlt (ohne sie anzulegen).
  - `hsbi_chk_get(int $pageId, string $key): ?array` – ein Eintrag im selben Format.
  - `hsbi_chk_add(int $pageId, string $key, int $userId): bool` – `false`, wenn der Punkt schon einen Haken hat (Unique-Verletzung abfangen, nicht vorher prüfen).
  - `hsbi_chk_remove(int $pageId, string $key): bool` – `false`, wenn kein Haken da war.

- [ ] **Step 1: Failing Tests** in `tests/theme/ChecklistenStoreTest.php`. Testseite `PAGE = 2000000001` (existiert nicht), Benutzer = erster Admin (`User::query()->orderBy('id')->first()`); jeder Test löscht vorher und nachher alle Zeilen mit `page_id = PAGE`.

```php
function test_add_then_read() {
    hsbi_chk_ensure_table();
    hsbi_assert_true(hsbi_chk_add(PAGE, 'k-0', admin_id()));
    $t = hsbi_chk_ticks(PAGE);
    hsbi_assert_same(admin_id(), $t['k-0']['user_id']);
    hsbi_assert_same(admin_name(), $t['k-0']['name']);
}
function test_add_duplicate_returns_false() {
    hsbi_chk_add(PAGE, 'k-0', admin_id());
    hsbi_assert_same(false, hsbi_chk_add(PAGE, 'k-0', admin_id()));
}
function test_remove() {
    hsbi_chk_add(PAGE, 'k-0', admin_id());
    hsbi_assert_true(hsbi_chk_remove(PAGE, 'k-0'));
    hsbi_assert_same(false, hsbi_chk_remove(PAGE, 'k-0'));
    hsbi_assert_same(null, hsbi_chk_get(PAGE, 'k-0'));
}
function test_deleted_user_has_null_name() {
    hsbi_chk_add(PAGE, 'k-1', 2000000002);
    hsbi_assert_same(null, hsbi_chk_ticks(PAGE)['k-1']['name']);
}
```

- [ ] **Step 2: Fehlschlag prüfen** – Run: `scripts/theme-test.sh --app tests/theme/ChecklistenStoreTest.php` → FAIL (undefinierte Funktion).
- [ ] **Step 3: Implementieren** mit `DB::table()` und `Illuminate\Database\QueryException` (SQLSTATE 23000) für Duplikate; `ticked_at` als `now('UTC')`.
- [ ] **Step 4: Tests grün** – gleicher Befehl → alle PASS.
- [ ] **Step 5: Commit** – `git commit -m "feat(checklisten): Tabelle für Haken"` (Dateien aus diesem Task).

### Task 3: Hooks, Routen, Oberfläche

**Files:**
- Create: `themes/hsbi-fb1/lib/checklisten.php`, `themes/hsbi-fb1/hsbi/checklisten.blade.php`
- Modify: `themes/hsbi-fb1/functions.php` (Kopfkommentar um Abschnitt „Checklisten“ ergänzen; am Ende `if (filter_var(env('HSBI_CHECKLISTEN', false), FILTER_VALIDATE_BOOLEAN)) { require __DIR__ . '/lib/checklisten.php'; }`)
- Modify: `themes/hsbi-fb1/public/hsbi.css`

**Interfaces:**
- Consumes: alle Funktionen aus Task 1 und 2.
- Produces (HTTP, in `ROUTES_REGISTER_WEB_AUTH`, damit CSRF und Anmeldung greifen):
  - `POST /checkliste/{pageId}/haken`, Formfeld `key` → `200 {"key","user_id","meta"}`; `409 {"key","user_id","meta","message":"Schon abgehakt"}`; `422`, wenn `key` nicht in `hsbi_chk_keys()` der gerenderten Seite; `403` ohne `comment-create-all`; `404`, wenn Seite nicht sichtbar oder Opt-out-Schlagwort gesetzt.
  - `DELETE /checkliste/{pageId}/haken`, Feld `key` → `200 {"key"}`; `403`, wenn weder eigener Haken noch `page-update`; `404`, wenn kein Haken.
  - `hsbi_chk_enabled_for_page(Page $page): bool` – Opt-out-Schlagwort prüfen.
- `lib/checklisten.php` requirt die beiden anderen Lib-Dateien und registriert:
  - `PAGE_CONTENT_POST_RENDER`: `null` zurückgeben, wenn Route-Controller `PageRevisionController` ist oder Opt-out gesetzt; sonst `hsbi_chk_apply($html, hsbi_chk_ticks($page->id))`.
  - `THEME_REGISTER_VIEWS`: `renderAfter('pages.parts.page-display', 'hsbi.checklisten')`.
- `hsbi/checklisten.blade.php`: nur bei `PageController@show` (gleiche Prüfung wie `hsbi_gallery_enabled_for_request`, aber ohne Galerie-Schlagwort) und `hsbi_chk_enabled_for_page`. Gibt `<script nonce=…>` mit `{pageId, canTick, canUpdate, userId, url}` aus. Das Skript: Checkbox anklickbar machen (`disabled` entfernen) für Punkte, die die Person setzen oder entfernen darf; Klick → `fetch` mit `X-CSRF-TOKEN` aus `meta[name=token]`; Entfernen mit `confirm('Haken entfernen?')`; Antwort-`meta` einsetzen bzw. entfernen; bei 409 den gelieferten Haken anzeigen und kurz `Schon abgehakt von …` einblenden; bei anderem Fehler Checkbox zurücksetzen und Meldung `Speichern nicht möglich. Bitte Seite neu laden.`
- CSS: `.hsbi-chk-meta` klein, Farbe `var(--hsbi-inactive)`, Abstand links; abhakbare Checkbox mindestens 24 × 24 px Klickfläche (Handy), `cursor: pointer`.

- [ ] **Step 1: Implementieren** wie oben. (Die Routen und Hooks testet Task 5 live; reine Logik ist in Task 1/2 abgedeckt.)
- [ ] **Step 2: Lokal ausrollen** – `rsync -a themes/hsbi-fb1/ ../app-data/www/themes/hsbi-fb1/`, in `../app-data/www/.env` `HSBI_CHECKLISTEN=true` ergänzen, dann `docker exec bookstack-bookstack-1 php /app/www/artisan view:clear`.
- [ ] **Step 3: Abgeschaltet-Prüfung** – vorher `HSBI_CHECKLISTEN` auf `false`: `curl -s -o /dev/null -w '%{http_code}' -X POST http://localhost:8081/checkliste/1/haken` → `404` (Route existiert nicht; nicht 419). Danach wieder `true` → derselbe Aufruf `419` (CSRF), Seite mit Aufgabenliste im Browser zeigt `data-hsbi-chk-key`.
- [ ] **Step 4: Unit-Tests aus Task 1/2 weiter grün** – `scripts/theme-test.sh tests/theme/ChecklistenHtmlTest.php` und `scripts/theme-test.sh --app tests/theme/ChecklistenStoreTest.php` → PASS.
- [ ] **Step 5: Commit** – `git commit -m "feat(checklisten): Abhaken in der Seitenansicht und Export"`.

### Task 4: Demo-Rollen, Konten, Beispielbuch

**Files:**
- Modify: `scripts/demo-wiki/content.py` (`ROLES`, `USERS`, neues Buch im Regal Organisation)
- Modify: `scripts/demo-wiki/permissions.py`
- Test: `scripts/demo-wiki/tests/test_permissions.py`, `scripts/demo-wiki/tests/test_content.py`

**Interfaces:**
- Produces:
  - `ROLES` enthält zusätzlich `{"display_name": "Angestellte", …, "permissions": ["comment-create-all", "templates-manage"]}` und `{"display_name": "Lehrende", …}` mit denselben Rechten; `SHK`, `WHK`, `Aushilfe` bekommen `"permissions": ["comment-create-all"]`. Beschreibungen erwähnen, dass Regal-/Buchrechte der Admin setzt.
  - `USERS` + `{"name": "Alex Angestellte", "email": "alex.angestellte@beispiel.test", "roles": ["Viewer", "Angestellte"]}`, `{"name": "Robin Lehrende", "email": "robin.lehrende@beispiel.test", "roles": ["Viewer", "Lehrende"]}`.
  - `ensure_roles()` setzt `permissions` aus `ROLES` beim Anlegen **und** per `PUT /roles/{id}` bei eigenen, schon vorhandenen Rollen (fremde Rollen nie ändern).
  - Buch `Veranstaltungen (Beispiel)` (`internal="Veranstaltungen"`) mit Seiten `Infotag – Vorlage (Beispiel)` (Aufgabenliste mit 6 Punkten, darunter zwei mit gleichem Text und ein verschachtelter Punkt) und `Infotag 14.03.2027 (Beispiel)` (gleicher Inhalt).
  - `internal_permissions("Veranstaltungen", roles)`: Fallback `CLOSED`; Angestellte und Lehrende `view/create/update`; WHK `view`; Editor alles; Konverter `view/update`. `SHELF_READERS` + `Angestellte`, `Lehrende`.

- [ ] **Step 1: Failing Tests**

```python
def test_internal_payload_veranstaltungen(self):
    ids = dict(ROLE_IDS, Angestellte=14, Lehrende=15)
    pl = as_map(internal_permissions("Veranstaltungen", ids))
    self.assertEqual(pl[14], {"view": True, "create": True, "update": True, "delete": False})
    self.assertEqual(pl[15], pl[14])
    self.assertEqual(pl[12], READ)
    self.assertNotIn(11, pl)  # SHK sieht das Buch nicht

def test_roles_get_comment_permission_on_rerun(self):
    # FakeApi mit vorhandener, eigener Rolle SHK ohne Rechte → nach ensure_roles PUT mit comment-create-all
    ...
    self.assertIn("comment-create-all", api.roles["SHK"]["permissions"])

def test_foreign_role_not_modified(self):
    # gleichnamige Rolle nicht in der Statusdatei → kein PUT
    self.assertEqual(api.count("PUT", "/roles"), 0)
```

In `test_content.py`: Buch `Veranstaltungen (Beispiel)` liegt im Regal `Organisation`; die Vorlage enthält genau 6 `class="task-list-item"`; alle Namen/Mails enden auf `@beispiel.test`.

- [ ] **Step 2: Fehlschlag prüfen** – Run (in `scripts/demo-wiki`): `python3 -m unittest discover -s tests -v` → neue Tests FAIL.
- [ ] **Step 3: Implementieren.** Falls die FakeApi `PUT /roles` oder `permissions` nicht abbildet, dort ergänzen.
- [ ] **Step 4: Alle Tests grün** – gleicher Befehl → OK.
- [ ] **Step 5: Commit** – `git commit -m "feat(demo-wiki): Rollen Angestellte und Lehrende, Beispielbuch Veranstaltungen"`.

### Task 5: Live-Prüfung und Demo-Haken

**Files:**
- Create: `scripts/demo-wiki/checklist_check.py`, `scripts/demo-wiki/tests/test_checklist_check.py`
- Modify: `scripts/demo-wiki/demo_wiki.py` (Checklisten-Prüfung nach der Zugriffsprüfung, auch bei `--nur-pruefen`), `scripts/demo-wiki/check.py` nur falls die Session-Klasse wiederverwendet werden muss (dann `post`/`delete` mit CSRF ergänzen).

**Interfaces:**
- Consumes: Web-Session aus `check.py` (`login`, `text`, CSRF aus `parse_csrf`), Konten aus `demo-creds.json`, Seiten-IDs aus der Statusdatei.
- Produces: `run_checklist_checks(base_url, state, creds) -> tuple[list[tuple[str, bool]], bool]`; gibt Tabelle `Prüfung | ok` aus. Hinterlässt auf `Infotag 14.03.2027 (Beispiel)` zwei Haken von „Jo WHK“ (Demo-Zustand); entfernt alle anderen Test-Haken wieder.

Prüfungen (Name in der Tabelle → erwartetes Ergebnis):
- `whk-hakt-ab` → Jo WHK POST Punkt 1: 200, Seiten-HTML enthält `✓ Jo WHK,`
- `doppelt` → Robin Lehrende POST Punkt 1: 409, Antwort enthält `Jo WHK`
- `unbekannter-punkt` → 422
- `ohne-kommentarrecht` → Kim Editor (Rolle Editor hat kein `comment-create-all`) POST: 403
- `unsichtbar` → Sam SHK POST auf die Seite: 404
- `ohne-csrf` → POST ohne Token: 419
- `fremden-haken-entfernen` → Robin Lehrende DELETE Punkt 1: 200 (hat `page-update` im Buch); erneut setzen als Jo WHK
- `fremden-haken-ohne-recht` → Robin Lehrende hakt Punkt 2 ab; Jo WHK (nur Leserecht) DELETE Punkt 2: 403; danach entfernt Robin den eigenen Haken wieder: 200
- `export-html` / `export-text` → `/books/…/page/…/export/html` bzw. `/export/plaintext` enthalten `Jo WHK`
- `export-pdf` → `/export/pdf` liefert 200 und `application/pdf` (Inhalt prüft Step 4 von Hand)
- `version-ohne-haken` → Versionsansicht der Seite enthält `hsbi-chk-meta` nicht
- `opt-out` → Schlagwort `Checkliste`=`aus` per API setzen: Seite ohne `data-hsbi-chk-key`, POST 404; Schlagwort wieder entfernen

- [ ] **Step 1: Failing Unit-Tests** für die reine Auswertung (`summarize(rows) -> bool`, Tabelle drucken) in `test_checklist_check.py`; Run: `python3 -m unittest tests.test_checklist_check -v` → FAIL.
- [ ] **Step 2: Implementieren**, Unit-Tests grün.
- [ ] **Step 3: Live laufen lassen** – aus `scripts/demo-wiki`: `python3 demo_wiki.py` (Aufbau inkl. neuer Rollen), dann `python3 demo_wiki.py --nur-pruefen` → alle Zeilen `ok`, Exitcode 0.
- [ ] **Step 4: Sichtprüfung** – PDF-Export der Seite und des Buchs `Veranstaltungen (Beispiel)` öffnen: Haken gesetzt, `✓ Jo WHK, …` sichtbar. Seite am Handy-Format (375 px) im Browser: Kästchen gut treffbar. Vorlage: Als Admin `Infotag – Vorlage (Beispiel)` als Vorlage markieren und als Standardvorlage des Buchs setzen (die API kann das Vorlagen-Kennzeichen nicht setzen; in `LIESMICH.md` als Handgriff vermerken), neue Seite anlegen → keine Haken.
- [ ] **Step 5: Commit** – `git commit -m "feat(demo-wiki): Live-Prüfung der Checklisten"`.

### Task 6: Doku und Betrieb

**Files:**
- Modify: `README.md` (Funktionen im Überblick + Konfiguration: `HSBI_CHECKLISTEN`, Tabelle, Rechte, Markdown-Export ohne Haken, Umformulieren entfernt den Haken)
- Modify: `.env.example` (`# HSBI_CHECKLISTEN=false` mit Kommentar), `compose.yaml` (`- HSBI_CHECKLISTEN=${HSBI_CHECKLISTEN:-false}` beim Dienst `bookstack`)
- Modify: `scripts/demo-wiki/LIESMICH.md` (neue Rollen, Konten, Vorlagen-Handgriff, Prüfung)
- Modify: `../Tutorial/Bookstack-Anleitung.md` (Abschnitt „Checklisten“: anlegen per Aufgabenliste/Vorlage, abhaken, wer darf, Abschalten per Schlagwort, Umformulieren entfernt den Haken, Markdown-Export ohne Haken). Liegt außerhalb des Repos, also nicht committen.

- [ ] **Step 1: Texte schreiben.**
- [ ] **Step 2: Prüfen** – `docker compose config -q` im Repo (mit vorhandener `.env` oder `--env-file .env.example`) → keine Ausgabe, Exitcode 0; alle Tests aus Task 1, 2, 4 noch grün.
- [ ] **Step 3: Commit** – `git commit -m "docs(checklisten): README, Demo-Anleitung, Konfiguration"`.
