"""Minimaler Bookstack-API-Client (nur Standardbibliothek), angelehnt an demo-wiki/bsapi.py."""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request

MAX_RETRIES = 8


class ApiError(Exception):
    def __init__(self, message: str, status: int = 0, body: str = ""):
        super().__init__(message)
        self.status = status
        self.body = body


class Api:
    def __init__(self, base_url: str, token_id: str, token_secret: str):
        self.base_url = base_url.rstrip("/")
        self._auth = f"Token {token_id}:{token_secret}"

    def _request(self, method: str, path: str, params: dict | None = None, data: dict | None = None):
        url = f"{self.base_url}/api{path}"
        if params:
            url += "?" + urllib.parse.urlencode(params)
        body = json.dumps(data).encode("utf-8") if data is not None else None
        req = urllib.request.Request(url, data=body, method=method)
        req.add_header("Authorization", self._auth)
        req.add_header("Accept", "application/json")
        if body is not None:
            req.add_header("Content-Type", "application/json")
        for attempt in range(MAX_RETRIES + 1):
            try:
                with urllib.request.urlopen(req, timeout=120) as resp:
                    raw = resp.read()
                break
            except urllib.error.HTTPError as e:
                if e.code == 429 and attempt < MAX_RETRIES:
                    # Bookstack begrenzt API-Aufrufe pro Minute: warten und erneut versuchen
                    wait = e.headers.get("Retry-After")
                    time.sleep(float(wait) if wait and wait.isdigit() else 10)
                    continue
                text = e.read().decode("utf-8", "replace")
                if e.code in (401, 403):
                    msg = f"API verweigert Zugriff ({e.code}) bei {method} {path}: Token und Rolle prüfen"
                else:
                    msg = f"API-Fehler {e.code} bei {method} {path}: {text[:500]}"
                raise ApiError(msg, e.code, text) from None
            except (urllib.error.URLError, OSError) as e:
                raise ApiError(f"Instanz nicht erreichbar: {self.base_url} ({e})", 0) from None
        return json.loads(raw) if raw else {}

    def get(self, path: str, params: dict | None = None) -> dict:
        return self._request("GET", path, params)

    def post(self, path: str, data: dict) -> dict:
        return self._request("POST", path, data=data)

    def put(self, path: str, data: dict) -> dict:
        return self._request("PUT", path, data=data)

    def search_pages(self, query: str) -> list[dict]:
        """Alle Seiten-Treffer einer Suche (inkl. tags, book_id), seitenweise."""
        out: list[dict] = []
        page = 1
        while True:
            res = self.get("/search", {"query": query, "count": 100, "page": page})
            data = res.get("data", [])
            out.extend(r for r in data if r.get("type") == "page")
            if not data or page * 100 >= res.get("total", 0):
                return out
            page += 1
