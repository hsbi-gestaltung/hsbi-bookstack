"""Demo-Medien erzeugen (Titelkarten-Videos, PDF-Anleitungen) und als Anhänge hochladen."""
from __future__ import annotations

import html
import shutil
import subprocess
import tempfile
from pathlib import Path

from bsapi import ApiError
from build import OwnershipError, State

CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

# Farbe je Werkstatt (Hintergrund, Schrift)
COLORS = {"objekt": ("#d7d2c3", "#000"), "foto": ("#000", "#fff"), "naeh": ("#c8a591", "#000")}


def _v(file, title, subtitle, codec="h264"):
    return {"file": file, "title": title, "subtitle": subtitle, "kind": "video", "codec": codec}


def _pdf(file, title):
    return {"file": file, "title": title, "subtitle": "Betriebsanleitung (Beispiel)", "kind": "pdf"}


MEDIA: dict[str, dict] = {
    "objekt-fks-1": _v("objekt-fks-1.mp4", "Formatkreissäge", "Sägeblatt wechseln"),
    "objekt-fks-2": _v("objekt-fks-2.mp4", "Formatkreissäge", "Schnittbreite einstellen"),
    "objekt-fks-pdf": _pdf("objekt-fks.pdf", "Formatkreissäge"),
    "objekt-bandsaege-1": _v("objekt-bandsaege-1.mp4", "Bandsäge", "Grundlagen und Sicherheit"),
    "objekt-bandsaege-pdf": _pdf("objekt-bandsaege.pdf", "Bandsäge"),
    "objekt-laser-1": _v("objekt-laser-1.mp4", "Lasercutter", "Material einlegen und fokussieren"),
    "objekt-laser-2": _v("objekt-laser-2.mov", "Lasercutter", "Auftrag aus der Software senden", "hevc"),
    "objekt-laser-pdf": _pdf("objekt-laser.pdf", "Lasercutter"),
    "objekt-3d-1": _v("objekt-3d-1.mp4", "3D-Drucker", "Filament wechseln"),
    "objekt-3d-pdf": _pdf("objekt-3d.pdf", "3D-Drucker"),
    "foto-blitz-1": _v("foto-blitz-1.mp4", "Blitzanlage", "Aufbau und Funkauslöser"),
    "foto-blitz-pdf": _pdf("foto-blitz.pdf", "Blitzanlage"),
    "foto-gf-1": _v("foto-gf-1.mp4", "Großformatkamera", "Scharfstellen mit Verstellungen"),
    "foto-gf-pdf": _pdf("foto-gf.pdf", "Großformatkamera"),
    "foto-hohlkehle-1": _v("foto-hohlkehle-1.mp4", "Hohlkehle", "Licht für freigestellte Aufnahmen"),
    "foto-hohlkehle-pdf": _pdf("foto-hohlkehle.pdf", "Hohlkehle"),
    "naeh-industrie-1": _v("naeh-industrie-1.mp4", "Industrienähmaschine", "Einfädeln"),
    "naeh-industrie-pdf": _pdf("naeh-industrie.pdf", "Industrienähmaschine"),
    "naeh-overlock-1": _v("naeh-overlock-1.mp4", "Overlock", "Fadenspannung einstellen"),
    "naeh-overlock-pdf": _pdf("naeh-overlock.pdf", "Overlock"),
    "naeh-buegel-1": _v("naeh-buegel-1.mp4", "Dampfbügelstation", "Sicher bügeln"),
    "naeh-buegel-pdf": _pdf("naeh-buegel.pdf", "Dampfbügelstation"),
    "orga-checkliste-pdf": {"file": "orga-checkliste.pdf", "title": "Checkliste erste Woche (SHK)",
                            "subtitle": "Interne Checkliste (Beispiel)", "kind": "pdf"},
}


def tools_available() -> bool:
    return shutil.which("ffmpeg") is not None and Path(CHROME).exists()


def _font_css(font_dir: Path | None) -> str:
    if not font_dir:
        return "body{font-family:Helvetica,Arial,sans-serif}"
    light = (Path(font_dir) / "HSBILausanne-300.otf").resolve()
    bold = (Path(font_dir) / "HSBILausanne-600.otf").resolve()
    if not (light.is_file() and bold.is_file()):
        return "body{font-family:Helvetica,Arial,sans-serif}"
    return (f"@font-face{{font-family:L;font-weight:300;src:url('file://{light}')}}"
            f"@font-face{{font-family:L;font-weight:600;src:url('file://{bold}')}}body{{font-family:L}}")


def _card_html(m: dict, mid: str, font_css: str) -> str:
    bg, fg = COLORS[mid.split("-")[0]]
    t, s = html.escape(m["title"]), html.escape(m["subtitle"])
    return (f"<!doctype html><html><head><meta charset='utf-8'><style>{font_css}"
            f"html,body{{margin:0;width:1280px;height:720px;background:{bg};color:{fg}}}"
            ".k{position:absolute;left:80px;top:72px;font-size:26px;font-weight:300}"
            ".t{position:absolute;left:80px;top:270px;font-size:72px;font-weight:600}"
            ".s{position:absolute;left:80px;top:372px;font-size:42px;font-weight:300}"
            f".l{{position:absolute;left:80px;right:80px;top:560px;border-top:2px solid {fg}}}"
            "</style></head><body><div class=k>Werkstatt-Tutorial · FB Gestaltung · Beispiel</div>"
            f"<div class=t>{t}</div><div class=s>{s}</div><div class=l></div></body></html>")


def _pdf_html(m: dict, font_css: str) -> str:
    t = html.escape(m["title"])
    return (f"<!doctype html><html><head><meta charset='utf-8'><style>{font_css}"
            "body{margin:40px}h1{font-weight:600}</style></head><body>"
            f"<h1>{t}</h1><p>Betriebsanleitung – Beispieldokument für die Demo des Werkstatt-Wikis.</p>"
            "<ol><li>Einweisung abwarten.</li><li>Gerät prüfen.</li><li>Arbeiten.</li><li>Aufräumen.</li></ol>"
            "</body></html>")


def _chrome(args: list[str], profile: Path) -> None:
    subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars",
                    f"--user-data-dir={profile}", *args],
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120)


def generate(media_dir: Path, font_dir: Path | None) -> list[Path]:
    """Erzeugt fehlende Mediendateien. Vorhandene bleiben unangetastet."""
    media_dir = Path(media_dir)
    media_dir.mkdir(parents=True, exist_ok=True)
    font_css = _font_css(font_dir)
    made: list[Path] = []
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        profile = tmp / "chrome"
        for mid, m in MEDIA.items():
            out = media_dir / m["file"]
            if out.exists():
                continue
            if m["kind"] == "pdf":
                src = tmp / f"{mid}.html"
                src.write_text(_pdf_html(m, font_css), encoding="utf-8")
                _chrome([f"--print-to-pdf={out}", "--no-pdf-header-footer", src.as_uri()], profile)
            else:
                src = tmp / f"{mid}.html"
                png = tmp / f"{mid}.png"
                src.write_text(_card_html(m, mid, font_css), encoding="utf-8")
                _chrome(["--window-size=1280,720", f"--screenshot={png}", src.as_uri()], profile)
                fg = COLORS[mid.split("-")[0]][1]
                bar = "black" if fg == "#000" else "white"
                codec = (["-c:v", "libx265", "-tag:v", "hvc1"] if m["codec"] == "hevc"
                         else ["-c:v", "libx264", "-movflags", "+faststart"])
                subprocess.run(
                    ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-loop", "1", "-i", str(png),
                     "-f", "lavfi", "-i", "sine=f=220:d=8", "-t", "8",
                     "-vf", f"drawbox=x=80:y=600:w='min(1120,80+t*140)':h=10:color={bar}@1:t=fill,format=yuv420p",
                     *codec, "-c:a", "aac", "-r", "25", "-shortest", str(out)],
                    check=True, timeout=300)
            made.append(out)
    return made


def _attachment_name(m: dict) -> str:
    return "Betriebsanleitung (PDF)" if m["kind"] == "pdf" else f"Video: {m['subtitle']}"


def attach_media(api, state: State, page_id: int, page_key: str, media_ids: list[str],
                 media_dir: Path) -> int:
    created = 0
    for mid in media_ids:
        m = MEDIA[mid]
        key = f"attachment:{page_key}/{m['file']}"
        oid = state.get(key)
        if oid is not None:
            try:
                if int(api.get(f"/attachments/{oid}").get("uploaded_to", 0)) == int(page_id):
                    continue
            except ApiError as e:
                if e.status != 404:
                    raise
            # Anhang fehlt oder hängt an einer alten (gelöschten) Seite: neu hochladen
            state.remove(key)
        name = _attachment_name(m)
        if api.list("/attachments", {"uploaded_to": page_id, "name": name}):
            raise OwnershipError(f"Anhang „{name}“ an Seite {page_id} existiert bereits, "
                                 "wurde aber nicht von diesem Skript angelegt.")
        obj = api.upload("/attachments", {"name": name, "uploaded_to": page_id}, Path(media_dir) / m["file"])
        state.set(key, obj["id"])
        created += 1
    return created


def add_media(api, state: State, pages: dict, media_dir: Path, font_dir: Path | None, log) -> int:
    """Erzeugt Medien und hängt sie an die Seiten. Rückgabe: Anzahl neuer Anhänge."""
    if not tools_available():
        log("Medien übersprungen: ffmpeg/Chrome fehlt. Seiten werden ohne Videos und PDFs angelegt.")
        return 0
    try:
        generate(media_dir, font_dir)
    except (subprocess.SubprocessError, OSError) as e:
        log(f"Medien übersprungen: Erzeugen fehlgeschlagen ({e}). Seiten bleiben ohne Videos und PDFs.")
        return 0
    created = 0
    for key, (page_id, page) in pages.items():
        if page.media:
            created += attach_media(api, state, page_id, key, page.media, media_dir)
    return created
