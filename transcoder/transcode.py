#!/usr/bin/env python3
"""
HSBI Bookstack video transcoder (replaces quickhelp-transcode.sh from QuickHelp).

Every INTERVAL_SECONDS it looks for video attachments (mp4, mov, m4v, avi, mkv) that
were not converted yet, re-encodes them with the QuickHelp streaming profile
(H.264 / AAC / faststart) and replaces the attachment through the Bookstack API.

- Attachment ID, order and existing <video src="/attachments/ID"> embeds stay valid.
- Converted files are marked twice:
  visible   – the attachment is renamed to "<Titel>.web.mp4" (QuickHelp convention),
  invisible – the file carries the metadata comment MARKER. Only the invisible marker
              decides whether a file is skipped, so renaming an attachment is harmless.
- Files younger than MIN_AGE_MINUTES (default 15) are left alone, like in QuickHelp.
- The original is kept in WORK_DIR until the replacement is verified; after a failed
  replacement it is uploaded again. Broken files are remembered and not retried until
  the attachment changes.

Reads:  Bookstack database (attachments table) and the files directory (read-only mount).
Writes: only through the Bookstack API (POST /api/attachments/{id} with _method=PUT).

CLI for testing without Bookstack:
  transcode.py probe FILE            -> prints whether FILE already carries the marker
  transcode.py convert IN OUT        -> converts IN to OUT with the profile and marker
  transcode.py once                  -> one full cycle, then exit
  transcode.py                       -> loop forever (container default)
"""

import json
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone

# ---------------------------------------------------------------------------
# Configuration (environment)
# ---------------------------------------------------------------------------

BOOKSTACK_URL = os.environ.get("BOOKSTACK_URL", "http://bookstack").rstrip("/")
API_TOKEN_ID = os.environ.get("BOOKSTACK_API_TOKEN_ID", "")
API_TOKEN_SECRET = os.environ.get("BOOKSTACK_API_TOKEN_SECRET", "")

DB_HOST = os.environ.get("DB_HOST", "bookstack_db")
DB_PORT = int(os.environ.get("DB_PORT", "3306"))
DB_USER = os.environ.get("DB_USERNAME", "bookstack")
DB_PASS = os.environ.get("DB_PASSWORD", "")
DB_NAME = os.environ.get("DB_DATABASE", "bookstack")

FILES_ROOT = os.environ.get("FILES_ROOT", "/files")          # = Bookstack storage/uploads/files
WORK_DIR = os.environ.get("WORK_DIR", "/work")
MIN_AGE_MINUTES = int(os.environ.get("MIN_AGE_MINUTES", "15"))
INTERVAL_SECONDS = int(os.environ.get("INTERVAL_SECONDS", "900"))
EXTENSIONS = [e.strip().lower() for e in os.environ.get("VIDEO_EXTENSIONS", "mp4,mov,m4v,avi,mkv").split(",") if e.strip()]

MARKER = "hsbi-web-v1"

# QuickHelp profile (quickhelp-profile.sh), unchanged
FFMPEG_OPTS = [
    "-c:v", "libx264",
    "-preset", "medium",
    "-crf", "23",
    "-profile:v", "high",
    "-level", "4.1",
    "-pix_fmt", "yuv420p",
    "-movflags", "+faststart",
    "-c:a", "aac",
    "-b:a", "128k",
    "-ar", "48000",
]

FAILED_FILE = os.path.join(WORK_DIR, "failed.json")


def log(msg):
    print(f"{datetime.now().strftime('%Y-%m-%d %H:%M:%S')} {msg}", flush=True)


# ---------------------------------------------------------------------------
# ffmpeg helpers
# ---------------------------------------------------------------------------

def probe(path):
    """Return ffprobe format/stream info as dict, or None if the file is unreadable."""
    try:
        out = subprocess.run(
            ["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", path],
            capture_output=True, text=True, timeout=120,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if out.returncode != 0:
        return None
    try:
        return json.loads(out.stdout)
    except ValueError:
        return None


def has_marker(info):
    tags = (info or {}).get("format", {}).get("tags", {}) or {}
    return any(k.lower() == "comment" and v == MARKER for k, v in tags.items())


def convert(src, dst):
    """Encode src to dst (mp4) with the streaming profile and the marker. Returns True on success."""
    cmd = ["ffmpeg", "-nostdin", "-y", "-v", "error", "-i", src,
           "-map", "0:v:0", "-map", "0:a:0?",
           *FFMPEG_OPTS,
           "-metadata", f"comment={MARKER}",
           "-f", "mp4", dst]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        log(f"  ffmpeg-Fehler: {result.stderr.strip()[-500:]}")
        return False
    info = probe(dst)
    if not info or not has_marker(info):
        log("  Ausgabe ungültig oder ohne Markierung")
        return False
    duration = float(info.get("format", {}).get("duration", 0) or 0)
    if duration <= 0:
        log("  Ausgabe hat keine Laufzeit")
        return False
    return True


# ---------------------------------------------------------------------------
# State: files that failed (not retried until the attachment changes)
# ---------------------------------------------------------------------------

def load_failed():
    try:
        with open(FAILED_FILE, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}


def save_failed(failed):
    tmp = FAILED_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(failed, fh, indent=2, ensure_ascii=False)
    os.replace(tmp, FAILED_FILE)


def failed_key(row):
    return f"{row['id']}:{row['path']}"


# ---------------------------------------------------------------------------
# Bookstack: database (read) and API (write)
# ---------------------------------------------------------------------------

def db_connect():
    import pymysql  # imported here so the CLI test modes work without it
    return pymysql.connect(host=DB_HOST, port=DB_PORT, user=DB_USER, password=DB_PASS,
                           database=DB_NAME, charset="utf8mb4", autocommit=True,
                           cursorclass=pymysql.cursors.DictCursor, connect_timeout=10)


def db_candidates(conn):
    placeholders = ",".join(["%s"] * len(EXTENSIONS))
    sql = (f"SELECT id, name, path, extension, updated_at FROM attachments "
           f"WHERE external = 0 AND LOWER(extension) IN ({placeholders}) "
           f"AND updated_at <= UTC_TIMESTAMP() - INTERVAL %s MINUTE ORDER BY id")
    with conn.cursor() as cur:
        cur.execute(sql, (*EXTENSIONS, MIN_AGE_MINUTES))
        return cur.fetchall()


def db_row(conn, attachment_id):
    with conn.cursor() as cur:
        cur.execute("SELECT id, name, path, extension, updated_at FROM attachments WHERE id = %s", (attachment_id,))
        return cur.fetchone()


def storage_path(row):
    rel = row["path"]
    prefix = "uploads/files/"
    if rel.startswith(prefix):
        rel = rel[len(prefix):]
    full = os.path.normpath(os.path.join(FILES_ROOT, rel))
    if not full.startswith(os.path.normpath(FILES_ROOT) + os.sep):
        raise ValueError(f"unsicherer Pfad: {row['path']}")
    return full


def api_headers():
    return ["-H", f"Authorization: Token {API_TOKEN_ID}:{API_TOKEN_SECRET}", "-H", "Accept: application/json"]


def api_reachable():
    try:
        result = subprocess.run(
            ["curl", "-sS", "-o", "/dev/null", "-w", "%{http_code}", "--max-time", "15",
             *api_headers(), f"{BOOKSTACK_URL}/api/attachments?count=1"],
            capture_output=True, text=True, timeout=30,
        )
    except (OSError, subprocess.TimeoutExpired):
        return False
    return result.stdout.strip() == "200"


def api_replace_file(attachment_id, file_path, name):
    """Replace the attachment's file. Returns (http_status, body)."""
    result = subprocess.run(
        ["curl", "-sS", "-o", "-", "-w", "\n%{http_code}", "--max-time", "7200",
         *api_headers(),
         "-F", "_method=PUT",
         "-F", f"name={name}",
         "-F", f"file=@{file_path};type=video/mp4;filename={name}",
         f"{BOOKSTACK_URL}/api/attachments/{attachment_id}"],
        capture_output=True, text=True,
    )
    body, _, status = result.stdout.rpartition("\n")
    return status.strip(), body[:500]


def mp4_name(name):
    """Visible marker: converted attachments are named "<Titel>.web.mp4" (QuickHelp convention)."""
    base = re.sub(r"\.(mp4|mov|m4v|avi|mkv)$", "", name.strip(), flags=re.IGNORECASE)
    base = re.sub(r"\.web$", "", base, flags=re.IGNORECASE)
    return (base or "Video") + ".web.mp4"


# ---------------------------------------------------------------------------
# One attachment
# ---------------------------------------------------------------------------

def process(conn, row, failed):
    aid = row["id"]
    src = storage_path(row)
    if not os.path.isfile(src):
        return  # file missing; nothing we can do safely

    info = probe(src)
    if info and has_marker(info):
        return  # already converted

    log(f"Anhang {aid} „{row['name']}“: wird umgewandelt")
    os.makedirs(WORK_DIR, exist_ok=True)
    out = os.path.join(WORK_DIR, f"{aid}.web.mp4")
    backup = os.path.join(WORK_DIR, f"{aid}.original")

    def fail(reason):
        log(f"Anhang {aid}: FEHLER – {reason}")
        failed[failed_key(row)] = {"name": row["name"], "reason": reason,
                                   "time": datetime.now(timezone.utc).isoformat()}
        save_failed(failed)

    try:
        if info is None:
            return fail("Datei nicht lesbar (kein gültiges Video)")
        if not convert(src, out):
            return fail("Umwandlung fehlgeschlagen")

        # Keep our own copy of the original until the replacement is verified.
        shutil.copyfile(src, backup)

        current = db_row(conn, aid)
        if not current or current["path"] != row["path"]:
            log(f"Anhang {aid}: wurde inzwischen geändert – Ergebnis verworfen")
            return

        name = mp4_name(row["name"])
        status, body = api_replace_file(aid, out, name)
        after = db_row(conn, aid)

        ok = (status == "200" and after is not None and after["path"] != row["path"]
              and (after["extension"] or "").lower() == "mp4")
        if ok:
            new_info = probe(storage_path(after))
            ok = bool(new_info) and has_marker(new_info)

        if ok:
            log(f"Anhang {aid}: OK – ersetzt durch „{name}“, Original gelöscht")
            failed.pop(failed_key(row), None)
            save_failed(failed)
            return

        # Replacement failed. If Bookstack already removed the original, put it back.
        log(f"Anhang {aid}: Ersetzen fehlgeschlagen (HTTP {status}) {body}")
        original_gone = after is None or not os.path.isfile(storage_path(after))
        if after is not None and (after["path"] != row["path"] or original_gone):
            r_status, r_body = api_replace_file_raw(aid, backup, row["name"], row["extension"])
            log(f"Anhang {aid}: Original wiederhergestellt (HTTP {r_status})")
        return fail(f"Ersetzen über die API fehlgeschlagen (HTTP {status})")
    finally:
        for path in (out, backup):
            try:
                os.remove(path)
            except OSError:
                pass


def api_replace_file_raw(attachment_id, file_path, name, extension):
    filename = name if name.lower().endswith("." + (extension or "").lower()) else f"{name}.{extension}"
    result = subprocess.run(
        ["curl", "-sS", "-o", "-", "-w", "\n%{http_code}", "--max-time", "7200",
         *api_headers(),
         "-F", "_method=PUT",
         "-F", f"name={name}",
         "-F", f"file=@{file_path};filename={filename}",
         f"{BOOKSTACK_URL}/api/attachments/{attachment_id}"],
        capture_output=True, text=True,
    )
    body, _, status = result.stdout.rpartition("\n")
    return status.strip(), body[:500]


# ---------------------------------------------------------------------------
# Cycle
# ---------------------------------------------------------------------------

def cycle():
    if not API_TOKEN_ID or not API_TOKEN_SECRET:
        log("Kein API-Token gesetzt (BOOKSTACK_API_TOKEN_ID / _SECRET) – nichts zu tun")
        return
    try:
        conn = db_connect()
    except Exception as exc:  # noqa: BLE001
        log(f"Datenbank nicht erreichbar: {exc}")
        return
    try:
        if not api_reachable():
            log("Bookstack-API nicht erreichbar oder Token ungültig – Durchlauf übersprungen")
            return
        failed = load_failed()
        rows = db_candidates(conn)
        for row in rows:
            if failed_key(row) in failed:
                continue
            try:
                process(conn, row, failed)
            except Exception as exc:  # noqa: BLE001
                log(f"Anhang {row['id']}: unerwarteter Fehler: {exc}")
    finally:
        conn.close()


def main(argv):
    if len(argv) >= 2 and argv[1] == "probe":
        info = probe(argv[2])
        print(json.dumps({"readable": info is not None, "marker": has_marker(info)}))
        return 0
    if len(argv) >= 2 and argv[1] == "convert":
        return 0 if convert(argv[2], argv[3]) else 1
    if len(argv) >= 2 and argv[1] == "once":
        cycle()
        return 0

    log(f"Video-Konverter gestartet: alle {INTERVAL_SECONDS} s, Mindestalter {MIN_AGE_MINUTES} min, "
        f"Formate {', '.join(EXTENSIONS)}")
    while True:
        cycle()
        time.sleep(INTERVAL_SECONDS)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
