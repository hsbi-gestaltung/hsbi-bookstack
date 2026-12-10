"""Live-Prüfung der interaktiven Checklisten gegen eine Bookstack-Instanz (Web-Sitzungen je Demo-Konto)."""
from __future__ import annotations

import json
import re

from check import WebSession
from content import USERS

BOOK = "Veranstaltungen (Beispiel)"
PAGE = "Infotag 14.03.2027 (Beispiel)"
TEMPLATE = "Infotag – Vorlage (Beispiel)"
KEY_RE = re.compile(r'<li\b[^>]*\bdata-hsbi-chk-key="([0-9a-f]{40}-[0-9]+)"[^>]*>', re.S)
META_RE = re.compile(r'<span class="hsbi-chk-meta">(.*?)</span>', re.S)


def summarize(rows: list[tuple[str, bool]]) -> bool:
    """True, wenn es Zeilen gibt und alle ok sind."""
    return bool(rows) and all(ok for _, ok in rows)


def print_table(rows: list[tuple[str, bool]]) -> bool:
    w = max([len(n) for n, _ in rows] + [7])
    print(f"{'Prüfung':<{w}}  ok")
    for name, ok in rows:
        print(f"{name:<{w}}  {'ok' if ok else 'FEHLER'}")
    return summarize(rows)


def item_keys(html: str) -> list[str]:
    """Kennungen aller Aufgabenpunkte im Seiten-HTML in Dokumentreihenfolge."""
    return KEY_RE.findall(html)


def ticked_users(html: str) -> dict[str, str]:
    """Kennung → Meta-Text (`✓ Name, Datum`) der abgehakten Punkte (auch bei verschachtelten Listen)."""
    tags = list(re.finditer(r'<li\b[^>]*>', html))
    out = {}
    for i, m in enumerate(tags):
        key = re.search(r'\bdata-hsbi-chk-key="([0-9a-f]{40}-[0-9]+)"', m.group(0))
        if not key or "data-hsbi-chk-user=" not in m.group(0):
            continue
        end = tags[i + 1].start() if i + 1 < len(tags) else len(html)
        meta = META_RE.search(html[m.end():end])
        out[key.group(1)] = meta.group(1) if meta else ""
    return out


def page_rendered(status: int, body: str, title: str) -> bool:
    """Positivkontrolle: Seite wurde wirklich geliefert (200, Titel und Aufgabenliste im Text)."""
    return status == 200 and title in body and "task-list-item" in body


def revision_clean(status: int, body: str, item_text: str) -> bool:
    """Versionsansicht zeigt die Aufgabenpunkte, aber weder Haken-Meta noch Kennungen."""
    return (status == 200 and "task-list-item" in body and item_text in body
            and '<span class="hsbi-chk-meta"' not in body and "data-hsbi-chk-key" not in body)


def _json(resp) -> dict:
    try:
        return json.loads(resp.text)
    except ValueError:
        return {}


def run_checklist_checks(base_url: str, state, creds: dict, api=None) -> tuple[list[tuple[str, bool]], bool]:
    """Führt die Prüfungen aus und druckt die Tabelle. `api` wird für Schlagwort (Opt-out) und Slugs gebraucht."""
    if api is None:
        raise ValueError("api erforderlich (Seiten-Slugs, Schlagwort Checkliste=aus)")
    page_id = state.get(f"page:{BOOK}/-/{PAGE}")
    book_id = state.get(f"book:{BOOK}")
    if not page_id or not book_id:
        raise RuntimeError("Beispielseite fehlt in der Statusdatei: erst das Skript ohne --nur-pruefen laufen lassen")
    page = api.get(f"/pages/{page_id}")
    bslug = api.get(f"/books/{book_id}")["slug"]
    pslug = page["slug"]
    page_path = f"/books/{bslug}/page/{pslug}"
    orig_tags = page.get("tags", [])

    users = {u["name"]: u for u in USERS}
    sess: dict[str, WebSession] = {}
    for name in ("Jo WHK", "Robin Lehrende", "Kim Editor", "Sam SHK"):
        entry = creds.get(users[name]["email"])
        if not entry:
            raise RuntimeError(f"Zugangsdaten für {name} fehlen in demo-creds.json")
        s = WebSession(base_url)
        if not s.login(users[name]["email"], entry["password"]):
            raise RuntimeError(f"Anmeldung als {name} fehlgeschlagen")
        sess[name] = s
    jo, robin, kim, sam = (sess[n] for n in ("Jo WHK", "Robin Lehrende", "Kim Editor", "Sam SHK"))

    tick = f"/checkliste/{page_id}/haken"
    rows: list[tuple[str, bool]] = []
    details: dict[str, str] = {}

    def rec(name: str, ok: bool, detail: str = "") -> None:
        rows.append((name, bool(ok)))
        if not ok:
            details[name] = detail

    def view_resp():
        return robin.request("GET", page_path, csrf=False)

    def view() -> str:
        r = view_resp()
        return r.text if r.status == 200 else ""

    def untick_all() -> None:
        for key in ticked_users(view()):
            robin.delete(tick, {"key": key})

    def set_tags(tags: list[dict]) -> None:
        api.put(f"/pages/{page_id}", {"tags": tags})

    try:
        # Ausgangszustand: Opt-out-Schlagwort und Haken aus früheren Läufen entfernen
        set_tags([t for t in orig_tags if not (t["name"].lower() == "checkliste" and t["value"].lower() == "aus")])
        orig_tags = api.get(f"/pages/{page_id}").get("tags", [])
        untick_all()
        keys = item_keys(view())
        if len(keys) < 3:
            raise RuntimeError(f"Seite hat nur {len(keys)} abhakbare Punkte (erwartet mind. 3)")
        k1, k2 = keys[0], keys[1]

        r = jo.post(tick, {"key": k1})
        rec("whk-hakt-ab", r.status == 200 and "✓ Jo WHK," in view(), f"{r.status} {r.text[:200]}")
        r = robin.post(tick, {"key": k1})
        rec("doppelt", r.status == 409 and "Jo WHK" in r.text, f"{r.status} {r.text[:200]}")
        r = jo.post(tick, {"key": "0" * 40 + "-0"})
        rec("unbekannter-punkt", r.status == 422, f"{r.status} {r.text[:200]}")
        r = kim.post(tick, {"key": k2})
        rec("ohne-kommentarrecht", r.status == 403, f"{r.status} {r.text[:200]}")
        r = sam.post(tick, {"key": k2})
        rec("unsichtbar", r.status == 404, f"{r.status} {r.text[:200]}")
        r = jo.post(tick, {"key": k2}, csrf=False)
        rec("ohne-csrf", r.status == 419, f"{r.status} {r.text[:200]}")

        r = robin.delete(tick, {"key": k1})
        vr = view_resp()
        gone = page_rendered(vr.status, vr.text, PAGE) and k1 not in ticked_users(vr.text)
        r2 = jo.post(tick, {"key": k1})
        rec("fremden-haken-entfernen", r.status == 200 and gone and r2.status == 200,
            f"delete {r.status} {r.text[:150]}, gone={gone}, retick {r2.status}")

        a = robin.post(tick, {"key": k2})
        b = jo.delete(tick, {"key": k2})
        still = k2 in ticked_users(view())
        c = robin.delete(tick, {"key": k2})
        rec("fremden-haken-ohne-recht", a.status == 200 and b.status == 403 and still and c.status == 200,
            f"robin post {a.status}, jo delete {b.status} {b.text[:100]}, still={still}, robin delete {c.status}")

        exp = f"{page_path}/export/"
        h = jo.request("GET", exp + "html", csrf=False)
        rec("export-html", h.status == 200 and "✓ Jo WHK," in h.text, f"{h.status}")
        t = jo.request("GET", exp + "plaintext", csrf=False)
        rec("export-text", t.status == 200 and "✓ Jo WHK," in t.text, f"{t.status}")
        p = jo.request("GET", exp + "pdf", csrf=False)
        # BookStack liefert PDFs als Download (octet-stream + .pdf-Dateiname); Magic-Bytes zählen
        disp = next((v for k, v in p.headers.items() if k.lower() == "content-disposition"), "")
        rec("export-pdf", p.status == 200 and p.body[:5] == b"%PDF-"
            and (p.content_type.startswith("application/pdf") or ".pdf" in disp),
            f"{p.status} {p.content_type} {disp}")

        # Versionsansicht: braucht eine Version; bei Bedarf per unverändertem Speichern erzeugen
        rev_path = f"{page_path}/revisions"
        def rev_ids() -> list[int]:
            return sorted({int(i) for i in re.findall(r'/revisions/(\d+)', jo.text(rev_path))})

        revs = rev_ids()
        if not revs:
            api.put(f"/pages/{page_id}", {"name": page["name"]})
            revs = rev_ids()
        if revs:
            newest = revs[-1]  # Versionsnummern wachsen; die höchste ist die jüngste
            v = jo.request("GET", f"{rev_path}/{newest}", csrf=False)
            rec("version-ohne-haken", revision_clean(v.status, v.text, "Beamer im Audimax aufbauen"),
                f"Version {newest}: {v.status}, Aufgabenliste={'task-list-item' in v.text}")
        else:
            rec("version-ohne-haken", False, "keine Version gefunden")

        set_tags(orig_tags + [{"name": "Checkliste", "value": "aus"}])
        ov = view_resp()
        o = jo.post(tick, {"key": k1})
        # Seite muss weiter sichtbar sein (200, Titel, Aufgabenliste), nur ohne Kennungen
        rec("opt-out", ov.status == 200 and PAGE in ov.text and "task-list-item" in ov.text
            and "data-hsbi-chk-key" not in ov.text and o.status == 404,
            f"Seite {ov.status}, Kennungen={'data-hsbi-chk-key' in ov.text}, POST {o.status}")
    finally:
        set_tags(orig_tags)

    # Demo-Zustand: genau zwei Haken von Jo WHK
    untick_all()
    ra, rb = jo.post(tick, {"key": k1}), jo.post(tick, {"key": k2})
    final = ticked_users(view())
    rec("demo-zustand", ra.status == 200 and rb.status == 200 and len(final) == 2
        and all("Jo WHK," in m for m in final.values()), f"{ra.status} {rb.status} {final}")

    ok = print_table(rows)
    for name, d in details.items():
        print(f"  {name}: {d}")
    return rows, ok
