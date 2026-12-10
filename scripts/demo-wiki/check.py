"""Prüft per echter Web-Anmeldung, wer welche internen Inhalte sieht."""
from __future__ import annotations

import http.cookiejar
import re
import urllib.error
import urllib.parse
import urllib.request
from typing import NamedTuple

from build import State
from content import ATKP_SHELF, SHELVES, USERS, WATCHER

# internes Buch (Book.internal) bzw. "shelf:<Regal>" → Rollen mit Leserecht; "public" = jeder
ACCESS = {
    "SHK": {"SHK", "WHK", "Editor", "Admin", WATCHER},
    "WHK": {"WHK", "Editor", "Admin", WATCHER},
    "Aushilfe": {"Aushilfe", "Editor", "Admin", WATCHER},
    "Veranstaltungen": {"Angestellte", "Lehrende", "WHK", "Editor", "Admin"},
    "Wiki-Pflege": {"Editor", "Admin", WATCHER},
    "Zugangsdaten": {"Zugangsdaten", "Admin"},
    "shelf:Personalangelegenheiten": {"SHK", "WHK", "Aushilfe", "Editor", "Admin", WATCHER},
    "shelf:Organisation": {"Angestellte", "Lehrende", "WHK", "Editor", "Admin"},
    "shelf:Zugangsdaten": {"Zugangsdaten", "Admin"},
}
# eindeutiger Seitentitel je internem Buch für die Suchprobe
SEARCH_MARKER = {"SHK": "Redaktionsablauf", "WHK": "Lehrunterstützung", "Aushilfe": "Eventfotografie",
                 "Veranstaltungen": "Infotag", "Wiki-Pflege": "HSBI-Abgleich", "Zugangsdaten": "Instagram"}
# Konten ohne Demo-Anmeldung, deren Buchrechte über die Rechte-API geprüft werden
STRUCTURAL = [("Dienstkonto Video-Konverter", "Zugangsdaten")]
PUBLIC_PROBE = "Objektwerkstatt"


def expected(roles: list[str], target: str) -> bool:
    if target == "public":
        return True
    return bool(set(roles) & ACCESS[target])


def parse_csrf(html: str) -> str:
    m = (re.search(r'name="_token"\s+value="([^"]+)"', html)
         or re.search(r'<meta\s+name="token"\s+content="([^"]+)"', html))
    if not m:
        raise ValueError("CSRF-Token nicht gefunden")
    return m.group(1)


def search_hit(html: str, book_slug: str) -> bool:
    """True, wenn die Ergebnisseite einen Link auf eine Seite oder ein Kapitel im Buch enthält.

    Der Suchbegriff selbst steht immer im Titel und in den Suchfeldern; er zählt nicht.
    """
    return re.search(r'href="[^"]*/books/%s/(page|chapter)/' % re.escape(book_slug), html) is not None


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


class Response(NamedTuple):
    status: int
    headers: dict
    body: bytes

    @property
    def text(self) -> str:
        return self.body.decode("utf-8", "replace")

    @property
    def content_type(self) -> str:
        return next((v for k, v in self.headers.items() if k.lower() == "content-type"), "")


class WebSession:
    def __init__(self, base_url: str):
        self.base_url = base_url.rstrip("/")
        self._csrf: str | None = None
        self.jar = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(self.jar), _NoRedirect())

    def _open(self, path: str, data: bytes | None = None) -> tuple[int, str, str]:
        req = urllib.request.Request(self.base_url + path, data=data)
        try:
            with self.opener.open(req, timeout=60) as r:
                return r.status, r.headers.get("Location", ""), r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            return e.code, e.headers.get("Location", ""), e.read().decode("utf-8", "replace")

    def login(self, email: str, password: str) -> bool:
        _, _, body = self._open("/login")
        form = urllib.parse.urlencode({"_token": parse_csrf(body), "email": email,
                                       "password": password}).encode()
        status, loc, _ = self._open("/login", form)
        return status in (302, 303) and not loc.rstrip("/").endswith("/login")

    def request(self, method: str, path: str, fields: dict | None = None, csrf: bool = True) -> Response:
        """Beliebige Anfrage mit Status, Kopfzeilen und Rohinhalt; Formularfelder und CSRF-Kopfzeile optional."""
        headers = {"Accept": "application/json"}
        data = None
        if fields is not None:
            data = urllib.parse.urlencode(fields).encode()
            headers["Content-Type"] = "application/x-www-form-urlencoded"
        if csrf:
            headers["X-CSRF-TOKEN"] = self.csrf()
        req = urllib.request.Request(self.base_url + path, data=data, method=method, headers=headers)
        try:
            with self.opener.open(req, timeout=120) as r:
                return Response(r.status, dict(r.headers), r.read())
        except urllib.error.HTTPError as e:
            return Response(e.code, dict(e.headers), e.read())

    def csrf(self) -> str:
        if self._csrf is None:
            self._csrf = parse_csrf(self.text("/"))
        return self._csrf

    def post(self, path: str, fields: dict | None = None, csrf: bool = True) -> Response:
        return self.request("POST", path, fields or {}, csrf)

    def delete(self, path: str, fields: dict | None = None, csrf: bool = True) -> Response:
        return self.request("DELETE", path, fields or {}, csrf)

    def visible(self, path: str) -> bool:
        status, _, _ = self._open(path)
        return status == 200

    def text(self, path: str) -> str:
        status, _, body = self._open(path)
        return body if status == 200 else ""


def _targets(api, state: State) -> list[tuple[str, str, str]]:
    """(Ziel-Schlüssel für expected, Beschreibung, Pfad oder 'search:<begriff>')."""
    out = []
    for shelf in SHELVES:
        sid = state.get(f"shelf:{shelf.name}")
        if shelf.internal:
            out.append((f"shelf:{shelf.name}", f"Regal {shelf.name}", f"/shelves/{api.get(f'/shelves/{sid}')['slug']}"))
        elif shelf.name == ATKP_SHELF and sid:
            out.append(("public", f"Regal {shelf.name} (öffentlich)", f"/shelves/{api.get(f'/shelves/{sid}')['slug']}"))
        for book in shelf.books:
            if not book.internal:
                continue
            bid = state.get(f"book:{book.name}")
            bslug = api.get(f"/books/{bid}")["slug"]
            out.append((book.internal, f"Buch {book.name}", f"/books/{bslug}"))
            pages = api.list("/pages", {"book_id": bid})
            if pages:
                out.append((book.internal, f"Seite in {book.name}", f"/books/{bslug}/page/{pages[0]['slug']}"))
            for pg in pages:
                for att in api.list("/attachments", {"uploaded_to": pg["id"]}):
                    out.append((book.internal, f"Anhang in {book.name}", f"/attachments/{att['id']}"))
            out.append((book.internal, f"Suche „{SEARCH_MARKER[book.internal]}“",
                        f"search:{SEARCH_MARKER[book.internal]}:{bslug}"))
    return out


def _structural_rows(api, state: State) -> list[tuple[str, str, bool, bool]]:
    """Rechte-API: Konto ohne Demo-Anmeldung darf das Buch weder sehen noch erben."""
    rows = []
    for role_name, book_name in STRUCTURAL:
        bid = state.get(f"book:{book_name}")
        if not bid:
            continue
        role = next(iter(api.list("/roles", {"display_name": role_name})), None)
        if role is None:
            continue
        perms = api.get(f"/content-permissions/book/{bid}")
        fb = perms.get("fallback_permissions")
        open_fallback = fb is None or bool(fb.get("view") or fb.get("inheriting"))
        granted = open_fallback or any(rp.get("role_id") == role["id"] and rp.get("view")
                                       for rp in perms.get("role_permissions", []))
        rows.append((role_name, f"Buch {book_name} (Rechte)", False, granted))
    return rows


def run_checks(api, base_url: str, state: State, creds: dict) -> tuple[list[tuple[str, str, bool, bool]], bool]:
    """Rückgabe: (Zeilen, öffentlicher Zugriff an?)."""
    actors: list[tuple[str, list[str], WebSession]] = [("Gast", [], WebSession(base_url))]
    for u in USERS:
        entry = creds.get(u["email"])
        if not entry:
            continue
        s = WebSession(base_url)
        if not s.login(u["email"], entry["password"]):
            raise RuntimeError(f"Anmeldung als {u['name']} fehlgeschlagen")
        actors.append((u["name"], u["roles"], s))
    pub_id = state.get(f"book:{PUBLIC_PROBE}")
    public_on = False
    if pub_id:
        public_on = actors[0][2].visible(f"/books/{api.get(f'/books/{pub_id}')['slug']}")
    targets = _targets(api, state)
    rows = []
    for name, roles, s in actors:
        for key, label, path in targets:
            if path.startswith("search:"):
                _, term, bslug = path.split(":", 2)
                actual = search_hit(s.text("/search?" + urllib.parse.urlencode({"term": term})), bslug)
            else:
                actual = s.visible(path)
            exp = expected(roles, key)
            if key == "public" and name == "Gast":
                exp = public_on  # Gäste sehen Öffentliches nur bei eingeschaltetem öffentlichem Zugriff
            rows.append((name, label, exp, actual))
    rows += _structural_rows(api, state)
    return rows, public_on


def print_table(rows: list[tuple[str, str, bool, bool]]) -> bool:
    ok_all = True
    w1 = max([len(r[0]) for r in rows] + [6])
    w2 = max([len(r[1]) for r in rows] + [4])
    print(f"{'Person':<{w1}}  {'Ziel':<{w2}}  erwartet  tatsächlich")
    for actor, target, exp, act in rows:
        ok = exp == act
        ok_all &= ok
        mark = "ok" if ok else "FEHLER"
        print(f"{actor:<{w1}}  {target:<{w2}}  {'sichtbar' if exp else 'gesperrt':<8}  "
              f"{'sichtbar' if act else 'gesperrt':<8}  {mark}")
    return ok_all
