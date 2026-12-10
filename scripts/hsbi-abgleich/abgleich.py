#!/usr/bin/env python3
"""HSBI-Abgleich: meldet Änderungen an verlinkten hsbi.de-Seiten.

Wiki-Seiten mit Schlagwort `HSBI-Quelle` = URL werden regelmäßig mit hsbi.de verglichen.
Ändert sich der Haupttext, entsteht (oder aktualisiert sich) im Buch `Wiki-Pflege` eine
Prüfseite mit Status `offen`. Ein Editor prüft die betroffenen Seiten und setzt den Status auf
`erledigt`; erst dann gilt der neue Stand als Referenz. Es wird nichts automatisch übernommen.
"""
from __future__ import annotations

import argparse
import difflib
import html
import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path

from bsclient import Api, ApiError
from fetcher import Fetcher, FetchError, Skipped

TAG_QUELLE = "HSBI-Quelle"
TAG_STATUS = "Status"
OFFEN, ERLEDIGT = "offen", "erledigt"
BOOK_PFLEGE = "Wiki-Pflege"
TITEL_PREFIX = "HSBI-Änderung: "
MAX_DIFF_ZEILEN = 300
MAX_ZEILENLAENGE = 400


def log(msg: str):
    print(f"{datetime.now():%Y-%m-%d %H:%M:%S} {msg}", flush=True)


# -- Diff & Seiteninhalt -----------------------------------------------------
def diff_html(alt: str, neu: str) -> str:
    zeilen = list(difflib.unified_diff(alt.splitlines(), neu.splitlines(),
                                       "alt", "neu", n=2, lineterm=""))
    if not zeilen:
        return "<p>Kein Textunterschied mehr zur letzten geprüften Fassung.</p>"
    gekuerzt = len(zeilen) > MAX_DIFF_ZEILEN
    out = []
    for z in zeilen[:MAX_DIFF_ZEILEN]:
        if len(z) > MAX_ZEILENLAENGE:
            z = z[:MAX_ZEILENLAENGE] + " [...]"
        out.append(html.escape(z))
    text = "\n".join(out)
    hinweis = (f"<p><em>Anzeige gekürzt: {len(zeilen) - MAX_DIFF_ZEILEN} weitere Zeilen "
               f"nur auf hsbi.de.</em></p>") if gekuerzt else ""
    return f"<pre>{text}</pre>{hinweis}"


def review_html(url: str, kind: str, alt: str, neu: str, seiten: list[dict],
                public_url: str, erkannt: datetime) -> str:
    u = html.escape(url, quote=True)
    liste = "".join(
        f'<li><a href="{html.escape(public_url, quote=True)}/link/{p["id"]}">'
        f'{html.escape(p.get("name", str(p["id"])))}</a></li>' for p in seiten
    ) or "<li>(keine Seite mehr mit diesem Schlagwort)</li>"
    if kind == "pdf":
        aenderung = ("<p>Die Quelle ist ein PDF. Ein Textvergleich ist nicht möglich, "
                     "die Datei hat sich (Prüfsumme) geändert. Bitte das PDF öffnen und "
                     "mit dem Wiki vergleichen.</p>")
    else:
        aenderung = ("<p>Unterschied (<code>-</code> alt, <code>+</code> neu) gegenüber der "
                     "zuletzt geprüften Fassung:</p>" + diff_html(alt, neu))
    return (
        f"<p>Änderung erkannt am {erkannt:%d.%m.%Y %H:%M}.</p>"
        f'<p>Quelle: <a href="{u}">{html.escape(url)}</a></p>'
        f"<h2>Betroffene Wiki-Seiten</h2><ul>{liste}</ul>"
        f"<h2>Änderung</h2>{aenderung}"
        "<h2>Was tun?</h2><ol>"
        "<li>Kurzinfo auf den betroffenen Seiten prüfen und bei Bedarf anpassen.</li>"
        "<li>Danach an dieser Seite das Schlagwort <strong>Status</strong> auf "
        "<code>erledigt</code> setzen.</li></ol>"
        "<p>Es wird nichts automatisch übernommen. Bis zur Bestätigung bleibt die zuletzt "
        "geprüfte Fassung der Vergleichsstand.</p>"
    )


def tag_values(page: dict, name: str) -> list[str]:
    return [t.get("value", "") for t in page.get("tags", []) if t.get("name") == name]


# -- Hauptlogik ----------------------------------------------------------------
class Abgleich:
    def __init__(self, api: Api, fetcher: Fetcher, state_path: Path, dry_run: bool = False,
                 public_url: str | None = None, logger=log):
        self.api = api
        self.fetcher = fetcher
        self.state_path = Path(state_path)
        self.dry_run = dry_run
        self.public_url = (public_url or api.base_url).rstrip("/")
        self.log = logger
        self.state: dict = {}
        self.book_id: int | None = None

    # state
    def load_state(self):
        try:
            self.state = json.loads(self.state_path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            self.state = {}
        self.state.setdefault("urls", {})

    def save_state(self):
        if self.dry_run:
            return
        tmp = self.state_path.with_suffix(self.state_path.suffix + ".tmp")
        tmp.write_text(json.dumps(self.state, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(self.state_path)

    # wiki
    def _pflege_buch(self) -> int:
        res = self.api.get("/books", {"filter[name]": BOOK_PFLEGE})
        for b in res.get("data", []):
            if b.get("name") == BOOK_PFLEGE:
                return b["id"]
        raise ApiError(f"Buch '{BOOK_PFLEGE}' nicht gefunden oder nicht sichtbar")

    def _sammeln(self):
        """(Quellen-Seiten je URL, Prüfseiten je URL) aus der Suche nach dem Schlagwort."""
        quellen: dict[str, list[dict]] = {}
        reviews: dict[str, dict] = {}
        for p in self.api.search_pages(f"[{TAG_QUELLE}]"):
            if "tags" not in p:
                p = self.api.get(f"/pages/{p['id']}")
            for url in tag_values(p, TAG_QUELLE):
                if not url:
                    continue
                if p.get("book_id") == self.book_id:
                    reviews.setdefault(url, p)
                else:
                    quellen.setdefault(url, []).append(p)
        return quellen, reviews

    def _review_status(self, page_id: int) -> str | None:
        """Status der Prüfseite; None wenn sie nicht mehr existiert."""
        try:
            page = self.api.get(f"/pages/{page_id}")
        except ApiError as e:
            if e.status == 404:
                return None
            raise
        werte = tag_values(page, TAG_STATUS)
        return werte[0].strip().lower() if werte else OFFEN

    def _schreibe_review(self, url, st, res, seiten, kind):
        titel = (TITEL_PREFIX + (res.title or url))[:250]
        inhalt = review_html(url, kind, st.get("text", ""), res.text, seiten,
                             self.public_url, datetime.now())
        tags = [{"name": TAG_QUELLE, "value": url}, {"name": TAG_STATUS, "value": OFFEN}]
        if self.dry_run:
            self.log(f"[Trockenlauf] würde Prüfseite {'aktualisieren' if st.get('review_page_id') else 'anlegen'}: {titel}")
            return
        daten = {"name": titel, "html": inhalt, "tags": tags}
        if st.get("review_page_id"):
            try:
                self.api.put(f"/pages/{st['review_page_id']}", daten)
                self.log(f"Prüfseite aktualisiert: {titel}")
                return
            except ApiError as e:
                if e.status != 404:
                    raise
                # Prüfseite wurde gelöscht (z. B. nach „erledigt“): neu anlegen
                st.pop("review_page_id", None)
        page = self.api.post("/pages", {**daten, "book_id": self.book_id})
        st["review_page_id"] = page["id"]
        self.log(f"Prüfseite angelegt: {titel}")

    def _url_pruefen(self, url: str, seiten: list[dict], review: dict | None):
        st = self.state["urls"].setdefault(url, {})
        if review and not st.get("review_page_id"):
            st["review_page_id"] = review["id"]
        try:
            res = self.fetcher.fetch(url)
        except Skipped as e:
            self.log(f"WARNUNG übersprungen: {e}")
            return
        except FetchError as e:
            self.log(f"FEHLER Abruf, neuer Versuch im nächsten Lauf: {e}")
            return

        if "hash" not in st:
            self.log(f"Erster Lauf, Ausgangsstand gespeichert: {url}")
            st.update(hash=res.hash, text=res.text, kind=res.kind)
            return

        # Bestätigung durch einen Editor?
        if st.get("pending") and st.get("review_page_id"):
            status = self._review_status(st["review_page_id"])
            if status is None:
                self.log(f"Prüfseite gelöscht, Meldung wird bei Bedarf neu angelegt: {url}")
                st.pop("review_page_id", None)
                st.pop("pending", None)
            elif status == ERLEDIGT:
                self.log(f"Bestätigt (erledigt), neuer Ausgangsstand: {url}")
                st.update(hash=res.hash, text=res.text, kind=res.kind)
                st.pop("pending", None)
                return

        if res.hash == st["hash"]:
            if st.pop("pending", None):
                self.log(f"Quelle wieder identisch mit geprüftem Stand: {url}")
                # Prüfseite bleibt offen, damit ein Editor die Rückkehr sieht
                self._schreibe_review(url, st, res, seiten, res.kind)
            return
        if st.get("pending") == res.hash:
            self.log(f"Änderung bereits gemeldet, wartet auf Prüfung: {url}")
            return
        self.log(f"Änderung erkannt: {url}")
        self._schreibe_review(url, st, res, seiten, res.kind)
        if not self.dry_run:
            st["pending"] = res.hash

    def run_once(self):
        self.load_state()
        self.book_id = self._pflege_buch()
        quellen, reviews = self._sammeln()
        self.log(f"{len(quellen)} verlinkte URL(s) gefunden")
        for url, seiten in quellen.items():
            try:
                self._url_pruefen(url, seiten, reviews.get(url))
            except ApiError as e:
                self.log(f"FEHLER Wiki-API bei {url}: {e}")
            self.save_state()   # nach jeder URL, ein Abbruch verliert nichts


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--once", action="store_true", help="ein Lauf, dann beenden (Cron/manuell)")
    ap.add_argument("--dry-run", action="store_true", help="nichts schreiben, nur anzeigen (ein Lauf)")
    args = ap.parse_args(argv)
    env = os.environ
    fehlt = [k for k in ("BOOKSTACK_URL", "BOOKSTACK_TOKEN_ID", "BOOKSTACK_TOKEN_SECRET") if not env.get(k)]
    if fehlt:
        print(f"Fehlende Konfiguration: {', '.join(fehlt)}", file=sys.stderr)
        return 2
    api = Api(env["BOOKSTACK_URL"], env["BOOKSTACK_TOKEN_ID"], env["BOOKSTACK_TOKEN_SECRET"])
    ab = Abgleich(api, Fetcher(log=log), Path(env.get("STATE_PATH", "./abgleich-state.json")),
                  dry_run=args.dry_run, public_url=env.get("BOOKSTACK_PUBLIC_URL"))
    einmal = args.once or args.dry_run
    intervall = int(env.get("INTERVAL", "86400"))
    while True:
        try:
            ab.run_once()
        except ApiError as e:
            log(f"FEHLER: {e}")
            if einmal:
                return 1
        if einmal:
            return 0
        time.sleep(intervall)


if __name__ == "__main__":
    sys.exit(main())
