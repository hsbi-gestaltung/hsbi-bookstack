"""Idempotenter Aufbau des Demo-Wikis.

Die Statusdatei hält fest, welche Objekte dieses Skript angelegt hat. Nur diese
werden wiederverwendet, aktualisiert oder (reset.py) gelöscht. Ein gleichnamiges
Objekt, das nicht in der Statusdatei steht, führt zum Abbruch.
"""
from __future__ import annotations

import html
import json
import re
from pathlib import Path

from bsapi import ApiError
from content import Book, Page, Shelf

INCLUDE_RE = re.compile(r"\{\{include:([\w-]+)\}\}")


class OwnershipError(Exception):
    pass


class State:
    def __init__(self, path: Path):
        self.path = Path(path)
        self._data: dict[str, int] = {}
        if self.path.is_file():
            self._data = json.loads(self.path.read_text(encoding="utf-8"))

    def get(self, key: str) -> int | None:
        return self._data.get(key)

    def set(self, key: str, oid: int) -> None:
        self._data[key] = int(oid)
        self.save()

    def remove(self, key: str) -> None:
        self._data.pop(key, None)

    def items(self) -> list[tuple[str, int]]:
        return list(self._data.items())

    def save(self) -> None:
        self.path.write_text(json.dumps(self._data, indent=1, ensure_ascii=False), encoding="utf-8")


LABELS = {"/shelves": "Regal", "/books": "Buch", "/chapters": "Kapitel", "/pages": "Seite",
          "/roles": "Rolle", "/users": "Konto"}


def ensure(api, state: State, kind: str, key: str, find: dict, create: dict,
           extra_match: dict | None = None, stats: dict | None = None) -> dict:
    """Liefert das eigene Objekt zu `key`; legt es an, wenn es fehlt.

    kind: API-Pfad wie "/books". find: Filter für die Namenssuche.
    extra_match: zusätzliche Felder, die lokal verglichen werden (z. B. chapter_id).
    """
    oid = state.get(key)
    if oid is not None:
        try:
            return api.get(f"{kind}/{oid}")
        except ApiError as e:
            if e.status != 404:
                raise
            state.remove(key)
            state.save()
    matches = [o for o in api.list(kind, find)
               if all(str(o.get(k)) == str(v) for k, v in (extra_match or {}).items())]
    if matches:
        label = LABELS.get(kind, kind)
        name = next(iter(find.values()))
        raise OwnershipError(
            f"{label} „{name}“ existiert bereits, wurde aber nicht von diesem Skript angelegt. "
            "Bitte umbenennen oder entfernen und erneut starten.")
    obj = api.post(kind, create)
    state.set(key, obj["id"])
    if stats is not None:
        stats["created"] = stats.get("created", 0) + 1
    return obj


def _resolve_includes(text: str, includes: dict[str, int]) -> str:
    def repl(m):
        k = m.group(1)
        if k not in includes:
            raise KeyError(f"Einbettung {{{{include:{k}}}}} verweist auf keine angelegte Seite")
        return "{{@%d}}" % includes[k]
    return INCLUDE_RE.sub(repl, text)


def _ensure_page(api, state, book: Book, chapter_name: str, chapter_id: int | None, page: Page,
                 book_id: int, includes: dict, stats: dict, created_pages: dict) -> dict:
    key = f"page:{book.name}/{chapter_name or '-'}/{page.name}"
    create = {"name": page.name, "html": _resolve_includes(page.html, includes), "tags": page.tags}
    if chapter_id:
        create["chapter_id"] = chapter_id
    else:
        create["book_id"] = book_id
    obj = ensure(api, state, "/pages", key, {"name": page.name, "book_id": book_id}, create,
                 extra_match={"chapter_id": chapter_id or 0}, stats=stats)
    if page.key:
        includes[page.key] = obj["id"]
    created_pages[key] = (obj["id"], page)
    return obj


def _ensure_book(api, state, book: Book, structure_only: bool, includes: dict, stats: dict,
                 created_pages: dict, protect=None) -> dict:
    obj = ensure(api, state, "/books", f"book:{book.name}", {"name": book.name},
                 {"name": book.name, "description_html": book.description_html, "tags": book.tags},
                 stats=stats)
    bid = obj["id"]
    if book.internal and protect:
        # Rechte sofort setzen, bevor Kapitel oder Seiten im internen Buch entstehen
        protect("book", book, bid)
    for ch in book.chapters:
        if structure_only and not book.internal:
            continue
        cobj = ensure(api, state, "/chapters", f"chapter:{book.name}/{ch.name}",
                      {"name": ch.name, "book_id": bid},
                      {"name": ch.name, "book_id": bid, "description_html": ch.description_html},
                      stats=stats)
        if structure_only:
            continue
        for pg in ch.pages:
            _ensure_page(api, state, book, ch.name, cobj["id"], pg, bid, includes, stats, created_pages)
    if not structure_only:
        for pg in book.pages:
            _ensure_page(api, state, book, "", None, pg, bid, includes, stats, created_pages)
    return obj


def _shelf_description(shelf: Shelf, books: dict[str, dict], base_url: str) -> str:
    desc = shelf.description_html
    if shelf.links_to:
        links = ", ".join(
            f'<a href="{base_url}/books/{books[n]["slug"]}">{html.escape(n)}</a>' for n in shelf.links_to)
        desc += f"<p>Genutzte Werkstätten: {links}</p>"
    return desc


def build(api, state: State, shelves: list[Shelf], structure_only: bool, base_url: str,
          stats: dict | None = None, pages_out: dict | None = None, protect=None) -> dict[str, int]:
    """Legt Regale, Bücher, Kapitel und (ohne structure_only) Seiten an.

    Rückgabe: Buchname → Buch-ID. pages_out (optional) erhält Statusschlüssel → (Seiten-ID, Page).
    """
    stats = stats if stats is not None else {}
    stats.setdefault("created", 0)
    includes: dict[str, int] = {}
    created_pages: dict = {} if pages_out is None else pages_out
    books: dict[str, dict] = {}
    for shelf in shelves:
        for book in shelf.books:
            if book.name not in books:
                books[book.name] = _ensure_book(api, state, book, structure_only, includes, stats, created_pages,
                                                protect)
    for shelf in shelves:
        desc = _shelf_description(shelf, books, base_url)
        book_ids = [books[b.name]["id"] for b in shelf.books]
        obj = ensure(api, state, "/shelves", f"shelf:{shelf.name}", {"name": shelf.name},
                     {"name": shelf.name, "description_html": desc, "books": book_ids}, stats=stats)
        if shelf.internal and protect:
            protect("shelf", shelf, obj["id"])
        current = [b["id"] if isinstance(b, dict) else b for b in obj.get("books", [])]
        if current != book_ids or obj.get("description_html") != desc:
            api.put(f"/shelves/{obj['id']}", {"description_html": desc, "books": book_ids})
    return {n: o["id"] for n, o in books.items()}
