"""Abruf von hsbi.de: robots.txt, Crawl-Delay, Hauptinhalt-Extraktion, Hash."""
from __future__ import annotations

import hashlib
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from html.parser import HTMLParser

USER_AGENT = "HSBI-Abgleich/1.0 (Wiki-Linkpruefung; read-only)"
ALLOWED_HOST = "www.hsbi.de"
DEFAULT_DELAY = 10.0
MAX_BYTES = 30 * 1024 * 1024


class FetchError(Exception):
    """Netzwerk-/HTTP-Fehler: protokollieren, nächster Lauf versucht es erneut."""


class Skipped(Exception):
    """URL wird bewusst nicht abgerufen (fremder Host, robots.txt)."""


@dataclass
class Result:
    kind: str          # "html" | "pdf"
    hash: str
    text: str          # leer bei PDF
    title: str


def is_allowed_url(url: str) -> bool:
    p = urllib.parse.urlsplit(url)
    return p.scheme == "https" and p.hostname == ALLOWED_HOST and p.port in (None, 443)


# -- robots.txt -----------------------------------------------------------
class Robots:
    """Eigener Parser: mehrere `User-agent: *`-Gruppen werden zusammengeführt
    (urllib.robotparser würde bei hsbi.de die zweite Gruppe mit Crawl-delay ignorieren)."""

    def __init__(self, text: str, agent: str = "hsbi-abgleich"):
        self.rules: list[tuple[bool, str]] = []   # (erlaubt, Muster)
        self.delay: float | None = None
        groups: list[tuple[list[str], list[tuple[str, str]]]] = []
        agents: list[str] = []
        body: list[tuple[str, str]] = []
        in_rules = False
        for raw in text.splitlines():
            line = raw.split("#", 1)[0].strip()
            if ":" not in line:
                continue
            key, val = (s.strip() for s in line.split(":", 1))
            key = key.lower()
            if key == "user-agent":
                if in_rules:
                    groups.append((agents, body))
                    agents, body, in_rules = [], [], False
                agents.append(val.lower())
            elif key in ("disallow", "allow", "crawl-delay"):
                in_rules = True
                body.append((key, val))
        if agents:
            groups.append((agents, body))
        specific = [g for g in groups if any(agent in a for a in g[0])]
        chosen = specific or [g for g in groups if "*" in g[0]]
        for _, rules in chosen:
            for key, val in rules:
                if key == "crawl-delay":
                    try:
                        self.delay = max(self.delay or 0.0, float(val))
                    except ValueError:
                        pass
                elif val:
                    self.rules.append((key == "allow", val))

    @staticmethod
    def _match(pattern: str, path: str) -> bool:
        rx = re.escape(pattern).replace(r"\*", ".*")
        if rx.endswith(r"\$"):
            rx = rx[:-2] + "$"
        return re.match(rx, path) is not None

    def allowed(self, url: str) -> bool:
        p = urllib.parse.urlsplit(url)
        path = p.path or "/"
        if p.query:
            path += "?" + p.query
        best_len, ok = -1, True
        for allow, pat in self.rules:
            if self._match(pat, path) and len(pat) > best_len:
                best_len, ok = len(pat), allow
        return ok


# -- HTML-Extraktion -------------------------------------------------------
VOID = {"br", "img", "hr", "input", "meta", "link", "area", "base", "col", "embed",
        "source", "track", "wbr"}
SKIP = {"script", "style", "noscript", "nav", "header", "footer", "svg", "template",
        "iframe", "form", "select", "button"}
BLOCK = {"p", "div", "li", "ul", "ol", "h1", "h2", "h3", "h4", "h5", "h6", "tr", "table",
         "section", "article", "blockquote", "br", "dd", "dt", "dl", "figure", "figcaption",
         "pre", "hr", "caption", "td", "th"}
# Reihenfolge = Priorität: Hauptinhalt der hsbi.de-Seiten ist <div id="text">
CONTAINER_IDS = ("text", "middle_col", "wrapper_main")


class _Extractor(HTMLParser):
    def __init__(self, container_id: str | None):
        super().__init__(convert_charrefs=True)
        self.container_id = container_id
        self.stack: list[str] = []
        self.start_depth: int | None = None
        self.skip_depth = 0
        self.parts: list[str] = []
        self.title = ""
        self._in_title = False
        self.h1 = ""
        self._in_h1 = False

    @property
    def active(self) -> bool:
        if self.container_id is None:
            return not self.skip_depth
        return self.start_depth is not None and not self.skip_depth

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "title":
            self._in_title = True
        if tag in VOID:
            if self.active and tag == "br":
                self.parts.append("\n")
            return
        self.stack.append(tag)
        if self.container_id and self.start_depth is None and a.get("id") == self.container_id:
            self.start_depth = len(self.stack)
        if self.start_depth is not None or self.container_id is None:
            if tag in SKIP:
                self.skip_depth += 1
            elif self.active and tag in BLOCK:
                self.parts.append("\n")
            if tag == "h1" and not self.skip_depth:
                self._in_h1 = True

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False
        if tag in VOID or tag not in self.stack:
            return
        while self.stack:
            t = self.stack.pop()
            if self.start_depth is not None or self.container_id is None:
                if t in SKIP and self.skip_depth:
                    self.skip_depth -= 1
                elif t in BLOCK and self.active:
                    self.parts.append("\n")
                if t == "h1":
                    self._in_h1 = False
            if self.start_depth is not None and len(self.stack) < self.start_depth:
                self.start_depth = None
                self.container_id = "\0fertig"   # nur erster Container
            if t == tag:
                break

    def handle_data(self, data):
        if self._in_title:
            self.title += data
        if self._in_h1:
            self.h1 += data
        if self.active:
            self.parts.append(data)


def _clean(parts: list[str]) -> str:
    text = "".join(parts).replace("\xa0", " ")
    lines = [re.sub(r"[ \t\r\f\v]+", " ", ln).strip() for ln in text.split("\n")]
    return "\n".join(ln for ln in lines if ln)


def extract_main(html: str) -> tuple[str, str]:
    """Liefert (Haupttext, Titel). Fällt auf <body> ohne Navigation zurück."""
    title = ""
    for cid in CONTAINER_IDS:
        ex = _Extractor(cid)
        ex.feed(html)
        text = _clean(ex.parts)
        if not title:
            title = (ex.h1 or ex.title).strip()
        if text:
            return text, re.sub(r"\s+", " ", ex.h1.strip() or ex.title.strip())
    ex = _Extractor(None)
    ex.feed(html)
    return _clean(ex.parts), re.sub(r"\s+", " ", (ex.h1 or ex.title).strip())


def sha(data: bytes | str) -> str:
    if isinstance(data, str):
        data = data.encode("utf-8")
    return hashlib.sha256(data).hexdigest()


# -- HTTP ------------------------------------------------------------------
class _SafeRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not is_allowed_url(newurl):
            raise urllib.error.URLError(f"Weiterleitung auf unzulässiges Ziel: {newurl}")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def default_opener(url: str, headers: dict) -> tuple[int, dict, bytes]:
    """Echter HTTP-Abruf: (Status, Header, Body). Tests ersetzen diese Funktion."""
    req = urllib.request.Request(url, headers=headers)
    opener = urllib.request.build_opener(_SafeRedirect)
    try:
        with opener.open(req, timeout=60) as resp:
            body = resp.read(MAX_BYTES + 1)
            return resp.status, {k.lower(): v for k, v in resp.headers.items()}, body
    except urllib.error.HTTPError as e:
        return e.code, {k.lower(): v for k, v in e.headers.items()}, b""


class Fetcher:
    def __init__(self, opener=default_opener, sleep=time.sleep, clock=time.monotonic,
                 log=print):
        self.opener = opener
        self.sleep = sleep
        self.clock = clock
        self.log = log
        self._last = None
        self._robots: Robots | None = None
        self._robots_error: str | None = None

    def _wait(self, delay: float):
        if self._last is not None:
            rest = delay - (self.clock() - self._last)
            if rest > 0:
                self.sleep(rest)

    def _get(self, url: str, delay: float):
        self._wait(delay)
        try:
            res = self.opener(url, {"User-Agent": USER_AGENT, "Accept-Language": "de"})
        except (urllib.error.URLError, OSError, TimeoutError) as e:
            raise FetchError(f"{url}: {e}") from None
        finally:
            self._last = self.clock()
        return res

    def _load_robots(self):
        if self._robots or self._robots_error:
            return
        status, _, body = self._get(f"https://{ALLOWED_HOST}/robots.txt", DEFAULT_DELAY)
        if status == 200:
            self._robots = Robots(body.decode("utf-8", "replace"))
        elif status in (404, 410):
            self._robots = Robots("")
        else:
            self._robots_error = f"robots.txt nicht lesbar (HTTP {status})"

    def fetch(self, url: str) -> Result:
        if not is_allowed_url(url):
            raise Skipped(f"{url}: nur https://{ALLOWED_HOST}/ ist erlaubt")
        self._load_robots()
        if self._robots is None:
            raise FetchError(f"{url}: {self._robots_error}")
        if not self._robots.allowed(url):
            raise Skipped(f"{url}: laut robots.txt nicht abrufbar (Disallow)")
        delay = self._robots.delay if self._robots.delay is not None else DEFAULT_DELAY
        status, headers, body = self._get(url, delay)
        if status != 200:
            raise FetchError(f"{url}: HTTP {status}")
        if len(body) > MAX_BYTES:
            raise FetchError(f"{url}: Antwort größer als {MAX_BYTES // 1024 // 1024} MB")
        ctype = headers.get("content-type", "").lower()
        if "pdf" in ctype or urllib.parse.urlsplit(url).path.lower().endswith(".pdf"):
            return Result("pdf", sha(body), "", "")
        m = re.search(r"charset=([\w-]+)", ctype)
        try:
            html = body.decode(m.group(1) if m else "utf-8", "replace")
        except LookupError:
            html = body.decode("utf-8", "replace")
        text, title = extract_main(html)
        if not text:
            raise FetchError(f"{url}: kein Haupttext gefunden (Seitenaufbau geändert?)")
        return Result("html", sha(text), text, title)
