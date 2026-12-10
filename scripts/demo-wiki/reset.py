"""Entfernt alle Objekte, die laut Statusdatei von diesem Skript stammen."""
from __future__ import annotations

from pathlib import Path

from bsapi import ApiError
from build import State

# Reihenfolge: Konten vor Rollen; Regale vor Büchern. Kapitel, Seiten und Anhänge
# verschwinden mit ihrem Buch (Papierkorb) und werden nicht einzeln gelöscht.
ORDER = [("user", "/users"), ("shelf", "/shelves"), ("book", "/books"), ("role", "/roles")]
CHILD_KINDS = ("chapter", "page", "attachment")


def _role_ids(user: dict) -> set[int]:
    return {r["id"] if isinstance(r, dict) else int(r) for r in user.get("roles", [])}


def _foreign_role_members(api, state: State) -> dict[int, list[str]]:
    """Rollen-ID → Namen fremder Konten, die diese Rolle haben."""
    own = {oid for key, oid in state.items() if key.startswith("user:")}
    out: dict[int, list[str]] = {}
    for u in api.list("/users"):
        if u["id"] in own:
            continue
        for rid in _role_ids(api.get(f"/users/{u['id']}")):
            out.setdefault(rid, []).append(u.get("name", str(u["id"])))
    return out


def reset(api, state: State, creds_path: Path | None = None, log=print) -> list[str]:
    removed: list[str] = []
    items = state.items()
    foreign = None
    for kind, path in ORDER:
        for key, oid in items:
            if key.split(":", 1)[0] != kind:
                continue
            if kind == "role":
                if foreign is None:
                    foreign = _foreign_role_members(api, state)
                if oid in foreign:
                    log(f"Rolle {key.split(':', 1)[1]} bleibt: fremde Konten sind Mitglied "
                        f"({', '.join(foreign[oid])}).")
                    continue
            try:
                api.delete(f"{path}/{oid}")
            except ApiError as e:
                if e.status != 404:
                    raise
            state.remove(key)
            state.save()
            removed.append(key)
    for key, _ in items:
        if key.split(":", 1)[0] in CHILD_KINDS:
            state.remove(key)
    state.save()
    if creds_path and Path(creds_path).exists():
        Path(creds_path).unlink()
    return removed
