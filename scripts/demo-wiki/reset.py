"""Entfernt alle Objekte, die laut Statusdatei von diesem Skript stammen."""
from __future__ import annotations

from pathlib import Path

from bsapi import ApiError
from build import State

# Reihenfolge: Konten vor Rollen; Regale vor Büchern. Kapitel, Seiten und Anhänge
# verschwinden mit ihrem Buch (Papierkorb) und werden nicht einzeln gelöscht.
ORDER = [("user", "/users"), ("shelf", "/shelves"), ("book", "/books"), ("role", "/roles")]
CHILD_KINDS = ("chapter", "page", "attachment")


def reset(api, state: State, creds_path: Path | None = None) -> list[str]:
    removed: list[str] = []
    items = state.items()
    for kind, path in ORDER:
        for key, oid in items:
            if key.split(":", 1)[0] != kind:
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
