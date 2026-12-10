"""In-Memory-Nachbau der benötigten Bookstack-API-Endpunkte für Tests."""
from __future__ import annotations

import copy
import re
from pathlib import Path

from bsapi import ApiError

TABLES = ("shelves", "books", "chapters", "pages", "roles", "users", "attachments")


def slugify(name: str) -> str:
    s = name.lower()
    for a, b in (("ä", "a"), ("ö", "o"), ("ü", "u"), ("ß", "ss")):
        s = s.replace(a, b)
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


class FakeApi:
    def __init__(self, base_url: str = "http://wiki.test"):
        self.base_url = base_url
        self.tables: dict[str, dict[int, dict]] = {t: {} for t in TABLES}
        self.permissions: dict[str, dict] = {}
        self.calls: list[tuple[str, str]] = []
        self._next = 100
        for rid, name in ((1, "Admin"), (2, "Editor"), (3, "Viewer"), (4, "Public"),
                          (5, "Dienstkonto Video-Konverter")):
            self.tables["roles"][rid] = {"id": rid, "display_name": name, "permissions": []}

    # -- Helfer für Tests ----------------------------------------------
    def seed(self, table: str, **obj) -> dict:
        obj.setdefault("id", self._new_id())
        if "name" in obj:
            obj.setdefault("slug", slugify(obj["name"]))
        self.tables[table][obj["id"]] = obj
        return obj

    def by_name(self, table: str, name: str) -> list[dict]:
        key = "display_name" if table == "roles" else "name"
        return [o for o in self.tables[table].values() if o.get(key) == name]

    def count(self, method: str, prefix: str = "") -> int:
        return sum(1 for m, p in self.calls if m == method and p.startswith(prefix))

    # -- intern ----------------------------------------------------------
    def _new_id(self) -> int:
        self._next += 1
        return self._next

    def _split(self, path: str) -> tuple[str, int | None]:
        parts = path.strip("/").split("/")
        return parts[0], (int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else None)

    def _missing(self, path):
        raise ApiError(f"API-Fehler 404 bei {path}", 404, "")

    # -- Schnittstelle wie bsapi.Api ------------------------------------
    def get(self, path: str, params: dict | None = None) -> dict:
        self.calls.append(("GET", path))
        if path.startswith("/content-permissions/"):
            return copy.deepcopy(self.permissions.get(path, {}))
        table, oid = self._split(path)
        if oid is None or oid not in self.tables[table]:
            self._missing(path)
        return copy.deepcopy(self.tables[table][oid])

    def list(self, path: str, filters: dict | None = None) -> list[dict]:
        self.calls.append(("LIST", path))
        table, _ = self._split(path)
        out = []
        for o in self.tables[table].values():
            if all(str(o.get(k)) == str(v) for k, v in (filters or {}).items()):
                out.append(copy.deepcopy(o))
        return out

    def post(self, path: str, data: dict) -> dict:
        self.calls.append(("POST", path))
        table, _ = self._split(path)
        obj = copy.deepcopy(data)
        obj["id"] = self._new_id()
        if "name" in obj:
            obj["slug"] = slugify(obj["name"])
        if table == "pages":
            if obj.get("chapter_id"):
                obj["book_id"] = self.tables["chapters"][obj["chapter_id"]]["book_id"]
            else:
                obj["chapter_id"] = 0
        if table == "shelves":
            obj["books"] = [{"id": b} for b in data.get("books", [])]
        self.tables[table][obj["id"]] = obj
        return copy.deepcopy(obj)

    def put(self, path: str, data: dict) -> dict:
        self.calls.append(("PUT", path))
        if path.startswith("/content-permissions/"):
            self.permissions[path] = copy.deepcopy(data)
            return copy.deepcopy(data)
        table, oid = self._split(path)
        if oid not in self.tables[table]:
            self._missing(path)
        obj = self.tables[table][oid]
        obj.update(copy.deepcopy(data))
        if table == "shelves" and "books" in data:
            obj["books"] = [{"id": b} for b in data["books"]]
        return copy.deepcopy(obj)

    def delete(self, path: str) -> None:
        self.calls.append(("DELETE", path))
        table, oid = self._split(path)
        if oid not in self.tables[table]:
            self._missing(path)
        del self.tables[table][oid]
        if table == "books":
            for t in ("chapters", "pages"):
                for k in [k for k, o in self.tables[t].items() if o.get("book_id") == oid]:
                    del self.tables[t][k]

    def upload(self, path: str, fields: dict, file_path: Path) -> dict:
        self.calls.append(("UPLOAD", path))
        obj = dict(fields)
        obj["uploaded_to"] = int(obj["uploaded_to"])
        obj["id"] = self._new_id()
        obj["file"] = Path(file_path).name
        self.tables["attachments"][obj["id"]] = obj
        return copy.deepcopy(obj)
