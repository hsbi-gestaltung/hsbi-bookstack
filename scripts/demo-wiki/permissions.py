"""Rollen, Demo-Konten und Inhaltsrechte."""
from __future__ import annotations

import json
import os
import secrets
from pathlib import Path

from bsapi import ConfigError
from build import State, ensure
from content import ROLES, SHELVES, USERS, WATCHER

BUILTIN = ("Admin", "Editor", "Viewer", "Dienstkonto Video-Konverter")
CONVERTER = "Dienstkonto Video-Konverter"

# internes Buch → Rollen, die es lesen dürfen
READERS = {"SHK": ["SHK", "WHK", WATCHER], "WHK": ["WHK", WATCHER], "Aushilfe": ["Aushilfe", WATCHER],
           "Veranstaltungen": ["WHK"], "Wiki-Pflege": [], "Zugangsdaten": []}
# internes Buch → Rollen, die zusätzlich anlegen und bearbeiten dürfen
WRITERS = {"Veranstaltungen": ["Angestellte", "Lehrende"], "Wiki-Pflege": [WATCHER]}
# internes Buch → Rollen mit allen Rechten inklusive Löschen
FULL = {"Zugangsdaten": ["Zugangsdaten"]}
# Ausnahmen vom Standard (Editor und Dienstkonto Video-Konverter bekommen sonst jedes interne Buch)
NO_EDITOR = {"Zugangsdaten"}
NO_CONVERTER = {"Zugangsdaten", "Wiki-Pflege"}
# internes Regal → Rollen, die es sehen dürfen
SHELF_READERS = {
    "Personalangelegenheiten": ["SHK", "WHK", "Aushilfe", "Editor", WATCHER],
    "Organisation": ["Angestellte", "Lehrende", "WHK", "Editor"],
    "Zugangsdaten": ["Zugangsdaten"],
}

CLOSED = {"inheriting": False, "view": False, "create": False, "update": False, "delete": False}


def _perm(role_id: int, view=False, create=False, update=False, delete=False) -> dict:
    return {"role_id": role_id, "view": view, "create": create, "update": update, "delete": delete}


def ensure_roles(api, state: State) -> dict[str, int]:
    existing = {r["display_name"]: r["id"] for r in api.list("/roles")}
    missing = [n for n in BUILTIN if n not in existing]
    if missing:
        raise ConfigError(f"Benötigte Rolle(n) fehlen in der Instanz: {', '.join(missing)}")
    roles = {n: existing[n] for n in BUILTIN}
    for r in ROLES:
        name = r["display_name"]
        obj = ensure(api, state, "/roles", f"role:{name}", {"display_name": name},
                     {"display_name": name, "description": r["description"],
                      "permissions": list(r["permissions"])})
        if set(obj.get("permissions", [])) != set(r["permissions"]):
            # eigene, schon vorhandene Rolle: Rechte nachziehen (fremde Rollen erreicht ensure() nie)
            api.put(f"/roles/{obj['id']}", {"permissions": list(r["permissions"])})
        roles[name] = obj["id"]
    return roles


def _read_creds(path: Path) -> dict:
    if path.is_file():
        return json.loads(path.read_text(encoding="utf-8"))
    return {}


def _write_creds(path: Path, data: dict) -> None:
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1, ensure_ascii=False)
    os.chmod(path, 0o600)


def ensure_users(api, state: State, roles: dict[str, int], creds_path: Path) -> None:
    creds_path = Path(creds_path)
    creds = _read_creds(creds_path)
    for u in USERS:
        email = u["email"]
        entry = creds.get(email)
        password = entry["password"] if entry else secrets.token_urlsafe(18)
        role_ids = [roles[r] for r in u["roles"]]
        was_owned = state.get(f"user:{email}") is not None
        obj = ensure(api, state, "/users", f"user:{email}", {"email": email},
                     {"name": u["name"], "email": email, "password": password, "roles": role_ids,
                      "send_invite": False})
        if not entry and was_owned:
            # eigenes Konto existiert, Passwort aber unbekannt: neu setzen
            api.put(f"/users/{obj['id']}", {"password": password})
        creds[email] = {"name": u["name"], "password": password}
    _write_creds(creds_path, creds)


def internal_permissions(book_role: str, roles: dict[str, int]) -> dict:
    perms = [_perm(roles[r], True, True, True) for r in WRITERS.get(book_role, [])]
    perms += [_perm(roles[r], True, True, True, True) for r in FULL.get(book_role, [])]
    perms += [_perm(roles[r], view=True) for r in READERS[book_role]]
    if book_role not in NO_EDITOR:
        perms.append(_perm(roles["Editor"], True, True, True, True))
    if book_role not in NO_CONVERTER:
        perms.append(_perm(roles[CONVERTER], view=True, update=True))
    return {"fallback_permissions": dict(CLOSED), "role_permissions": perms}


def shelf_permissions(roles: dict[str, int], shelf_name: str) -> dict:
    return {"fallback_permissions": dict(CLOSED),
            "role_permissions": [_perm(roles[r], view=True) for r in SHELF_READERS[shelf_name]]}


def protector(api, roles: dict[str, int]):
    """Callback für build(): setzt Rechte direkt nach dem Anlegen interner Bücher/Regale."""
    def protect(kind: str, item, oid: int) -> None:
        if kind == "book":
            api.put(f"/content-permissions/book/{oid}", internal_permissions(item.internal, roles))
        else:
            api.put(f"/content-permissions/bookshelf/{oid}", shelf_permissions(roles, item.name))
    return protect


def apply_permissions(api, state: State, roles: dict[str, int]) -> None:
    for shelf in SHELVES:
        if shelf.internal:
            sid = state.get(f"shelf:{shelf.name}")
            if sid:
                api.put(f"/content-permissions/bookshelf/{sid}", shelf_permissions(roles, shelf.name))
        for book in shelf.books:
            if book.internal:
                bid = state.get(f"book:{book.name}")
                if bid:
                    api.put(f"/content-permissions/book/{bid}", internal_permissions(book.internal, roles))
