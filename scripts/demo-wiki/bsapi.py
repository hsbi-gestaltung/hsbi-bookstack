"""Minimaler Client für die Bookstack-REST-API (nur Standardbibliothek)."""
from __future__ import annotations

import json
import mimetypes
import secrets
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

REQUIRED_KEYS = ("BOOKSTACK_URL", "BOOKSTACK_TOKEN_ID", "BOOKSTACK_TOKEN_SECRET")
PAGE_SIZE = 100
MAX_RETRIES = 8


class ConfigError(Exception):
    """Fehlende oder unvollständige Konfiguration."""


class ApiError(Exception):
    def __init__(self, message: str, status: int = 0, body: str = ""):
        super().__init__(message)
        self.status = status
        self.body = body


def load_env(path: Path) -> dict[str, str]:
    path = Path(path)
    if not path.is_file():
        raise ConfigError(f"Konfigurationsdatei fehlt: {path} (Vorlage: .env.example)")
    env: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        env[key.strip()] = value.strip().strip('"').strip("'")
    missing = [k for k in REQUIRED_KEYS if not env.get(k)]
    if missing:
        raise ConfigError(f"In {path} fehlt: {', '.join(missing)}")
    env["BOOKSTACK_URL"] = env["BOOKSTACK_URL"].rstrip("/")
    return env


class Api:
    def __init__(self, base_url: str, token_id: str, token_secret: str):
        self.base_url = base_url.rstrip("/")
        self._auth = f"Token {token_id}:{token_secret}"

    # -- intern ---------------------------------------------------------
    def _request(self, method: str, path: str, params: dict | None = None,
                 data: bytes | None = None, content_type: str | None = None):
        url = f"{self.base_url}/api{path}"
        if params:
            url += "?" + urllib.parse.urlencode(params)
        req = urllib.request.Request(url, data=data, method=method)
        req.add_header("Authorization", self._auth)
        req.add_header("Accept", "application/json")
        if content_type:
            req.add_header("Content-Type", content_type)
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
                self._raise(e, method, path)
            except (urllib.error.URLError, OSError) as e:
                raise ApiError(f"Instanz nicht erreichbar: {self.base_url} ({e})", 0) from None
        if not raw:
            return {}
        return json.loads(raw)

    @staticmethod
    def _raise(e, method, path):
        body = e.read().decode("utf-8", "replace")
        if e.code in (401, 403):
            msg = f"API verweigert Zugriff ({e.code}) bei {method} {path}: Token und Rolle prüfen"
        else:
            msg = f"API-Fehler {e.code} bei {method} {path}: {body[:500]}"
        raise ApiError(msg, e.code, body) from None

    def _json(self, method: str, path: str, data: dict):
        return self._request(method, path, data=json.dumps(data).encode("utf-8"),
                             content_type="application/json")

    # -- öffentlich -----------------------------------------------------
    def get(self, path: str, params: dict | None = None) -> dict:
        return self._request("GET", path, params)

    def list(self, path: str, filters: dict | None = None) -> list[dict]:
        out: list[dict] = []
        offset = 0
        while True:
            params = {f"filter[{k}]": v for k, v in (filters or {}).items()}
            params.update({"count": PAGE_SIZE, "offset": offset})
            res = self.get(path, params)
            data = res.get("data", [])
            out.extend(data)
            offset += len(data)
            if not data or offset >= res.get("total", 0):
                return out

    def post(self, path: str, data: dict) -> dict:
        return self._json("POST", path, data)

    def put(self, path: str, data: dict) -> dict:
        return self._json("PUT", path, data)

    def delete(self, path: str) -> None:
        self._request("DELETE", path)

    def upload(self, path: str, fields: dict, file_path: Path) -> dict:
        file_path = Path(file_path)
        boundary = "----demo" + secrets.token_hex(12)
        parts: list[bytes] = []
        for k, v in fields.items():
            parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode())
        ctype = mimetypes.guess_type(file_path.name)[0] or "application/octet-stream"
        parts.append(
            f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{file_path.name}"\r\n'
            f"Content-Type: {ctype}\r\n\r\n".encode()
        )
        parts.append(file_path.read_bytes())
        parts.append(f"\r\n--{boundary}--\r\n".encode())
        return self._request("POST", path, data=b"".join(parts),
                             content_type=f"multipart/form-data; boundary={boundary}")
