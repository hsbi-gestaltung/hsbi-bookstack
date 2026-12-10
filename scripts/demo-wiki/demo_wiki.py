#!/usr/bin/env python3
"""Demo-Wiki für den FB Gestaltung anlegen, prüfen oder entfernen.

Aufrufe siehe LIESMICH.md.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from bsapi import Api, ApiError, ConfigError, load_env  # noqa: E402
from build import OwnershipError, State, build  # noqa: E402

STATE_FILE = HERE / "demo-state.json"
CREDS_FILE = HERE / "demo-creds.json"
MEDIA_DIR = HERE / "media"


def log(msg: str) -> None:
    print(msg, flush=True)


def run(args) -> int:
    env = load_env(Path(args.env))
    base = env["BOOKSTACK_URL"]
    api = Api(base, env["BOOKSTACK_TOKEN_ID"], env["BOOKSTACK_TOKEN_SECRET"])
    version = api.get("/system").get("version", "?")
    log(f"Bookstack {version} unter {base}")
    state = State(STATE_FILE)

    if args.reset:
        from reset import reset
        removed = reset(api, state, CREDS_FILE)
        log(f"Entfernt: {len(removed)} Objekte (Inhalte liegen im Papierkorb).")
        return 0

    if not args.nur_pruefen:
        import content
        from media import add_media
        from permissions import ensure_roles, ensure_users, protector
        stats: dict = {}
        pages: dict = {}
        roles = ensure_roles(api, state)
        build(api, state, content.SHELVES, structure_only=args.nur_struktur, base_url=base,
              stats=stats, pages_out=pages, protect=protector(api, roles))
        log(f"Struktur und Rechte gesetzt. Neu angelegt: {stats['created']} Objekte.")
        if args.nur_struktur:
            log("Nur Struktur: keine Seiten, Medien oder Demo-Konten.")
            return 0
        ensure_users(api, state, roles, CREDS_FILE)
        n = add_media(api, state, pages, MEDIA_DIR, Path(args.fonts) if args.fonts else None, log)
        log(f"Anhänge neu hochgeladen: {n}. Demo-Zugangsdaten: {CREDS_FILE.name}")

    from check import print_table, run_checks
    creds = json.loads(CREDS_FILE.read_text(encoding="utf-8")) if CREDS_FILE.is_file() else {}
    rows, public_on = run_checks(api, base, state, creds)
    log("")
    ok = print_table(rows)
    if not public_on:
        log("\nHinweis: Öffentlicher Zugriff ist aus. Gäste sehen auch die öffentlichen Bereiche nicht.\n"
            "Einschalten unter Einstellungen → Anpassung → Öffentlicher Zugriff.")
    log("\nPrüfung: " + ("alles wie erwartet." if ok else "ABWEICHUNGEN gefunden, siehe FEHLER."))

    from checklist_check import run_checklist_checks
    log("\nCheckliste:")
    try:
        _, chk_ok = run_checklist_checks(base, state, creds, api)
    except (RuntimeError, ValueError, OSError, ApiError) as e:
        # Erwartbare Fehler (Funktion aus, Anmeldung, Netz): Meldung ohne Traceback, Zugriffsprüfung bleibt gültig.
        log(f"Checklisten-Prüfung FEHLER: {e} (ist HSBI_CHECKLISTEN aktiv?)")
        return 1
    log("Checklisten-Prüfung: " + ("alles wie erwartet." if chk_ok else "ABWEICHUNGEN gefunden, siehe FEHLER."))
    return 0 if ok and chk_ok else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Demo-Wiki anlegen, prüfen oder entfernen.")
    ap.add_argument("--nur-struktur", action="store_true",
                    help="nur Regale, Bücher, leere interne Kapitel, Rollen und Rechte")
    ap.add_argument("--reset", action="store_true", help="alle vom Skript angelegten Objekte entfernen")
    ap.add_argument("--nur-pruefen", action="store_true", help="nur prüfen: Zugriffs- und Checklisten-Prüfung (schreibt Haken und kurz ein Schlagwort)")
    ap.add_argument("--fonts", help="Ordner mit HSBILausanne-300.otf/-600.otf für die Demo-Medien")
    ap.add_argument("--env", default=str(HERE / ".env"), help="Pfad zur .env (Standard: neben dem Skript)")
    args = ap.parse_args(argv)
    try:
        return run(args)
    except (ConfigError, ApiError, OwnershipError) as e:
        print(f"Fehler: {e}", file=sys.stderr)
        return 2
    except (RuntimeError, ValueError, OSError, subprocess.SubprocessError) as e:
        # ValueError umfasst kaputtes JSON (Statusdatei, Antwort), OSError auch Verbindungsabbrüche
        print(f"Fehler: {type(e).__name__}: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
