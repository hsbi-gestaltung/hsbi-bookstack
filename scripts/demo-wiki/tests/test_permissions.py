import json
import os
import tempfile
import unittest
from pathlib import Path

import content as C
from bsapi import ConfigError
from build import OwnershipError, State, build
from permissions import (apply_permissions, ensure_roles, ensure_users, internal_permissions,
                         shelf_permissions)
from tests.fake_api import FakeApi

ROLE_IDS = {"Admin": 1, "Editor": 2, "Viewer": 3, "Public": 4, "Dienstkonto Video-Konverter": 5,
            "SHK": 11, "WHK": 12, "Aushilfe": 13, "Angestellte": 14, "Lehrende": 15,
            "Dienstkonto HSBI-Abgleich": 16, "Zugangsdaten": 17}
RW = {"view": True, "create": True, "update": True, "delete": False}
ALL = {"view": True, "create": True, "update": True, "delete": True}
READ = {"view": True, "create": False, "update": False, "delete": False}
CONV = {"view": True, "create": False, "update": True, "delete": False}
CLOSED = {"inheriting": False, "view": False, "create": False, "update": False, "delete": False}


def as_map(payload):
    return {r["role_id"]: {k: r[k] for k in ("view", "create", "update", "delete")}
            for r in payload["role_permissions"]}


class PayloadTests(unittest.TestCase):
    def test_internal_payload_shk(self):
        pl = internal_permissions("SHK", ROLE_IDS)
        self.assertEqual(pl["fallback_permissions"], CLOSED)
        self.assertEqual(as_map(pl), {11: READ, 12: READ, 16: READ, 2: ALL, 5: CONV})

    def test_internal_payload_whk_excludes_shk(self):
        self.assertEqual(as_map(internal_permissions("WHK", ROLE_IDS)), {12: READ, 16: READ, 2: ALL, 5: CONV})

    def test_internal_payload_aushilfe(self):
        self.assertEqual(as_map(internal_permissions("Aushilfe", ROLE_IDS)), {13: READ, 16: READ, 2: ALL, 5: CONV})

    def test_converter_view_update_only(self):
        for r in ("SHK", "WHK", "Aushilfe"):
            self.assertEqual(as_map(internal_permissions(r, ROLE_IDS))[5], CONV)

    def test_internal_payload_veranstaltungen(self):
        pl = internal_permissions("Veranstaltungen", ROLE_IDS)
        self.assertEqual(pl["fallback_permissions"], CLOSED)
        m = as_map(pl)
        self.assertEqual(m[14], RW)
        self.assertEqual(m[15], m[14])
        self.assertEqual(m[12], READ)
        self.assertEqual(m[2], ALL)
        self.assertEqual(m[5], CONV)
        self.assertNotIn(11, m)  # SHK sieht das Buch nicht
        self.assertNotIn(13, m)

    def test_shelf_payload(self):
        pl = shelf_permissions(ROLE_IDS, "Organisation")
        self.assertEqual(pl["fallback_permissions"], CLOSED)
        self.assertEqual(as_map(pl), {14: READ, 15: READ, 12: READ, 2: READ})
        pl = shelf_permissions(ROLE_IDS, "Zugangsdaten")
        self.assertEqual(pl["fallback_permissions"], CLOSED)
        self.assertEqual(as_map(pl), {17: READ})
        pl = shelf_permissions(ROLE_IDS, "Personalangelegenheiten")
        self.assertEqual(pl["fallback_permissions"], CLOSED)
        self.assertEqual(as_map(pl), {11: READ, 12: READ, 13: READ, 2: READ, 16: READ})

    def test_zugangsdaten_payload_excludes_editor_converter_watcher(self):
        pl = internal_permissions("Zugangsdaten", ROLE_IDS)
        self.assertEqual(pl["fallback_permissions"], CLOSED)
        self.assertEqual(as_map(pl), {17: ALL})
        for rid in (2, 5, 16, 3, 4):  # Editor, Konverter, Abgleich, Viewer, Public
            self.assertNotIn(rid, as_map(pl))

    def test_wiki_pflege_payload(self):
        pl = internal_permissions("Wiki-Pflege", ROLE_IDS)
        self.assertEqual(pl["fallback_permissions"], CLOSED)
        self.assertEqual(as_map(pl), {16: {"view": True, "create": True, "update": True, "delete": False},
                                      2: ALL})
        self.assertNotIn(5, as_map(pl))

    def test_watcher_cannot_touch_personal_books(self):
        for b in ("SHK", "WHK", "Aushilfe"):
            self.assertEqual(as_map(internal_permissions(b, ROLE_IDS))[16], READ)


class RoleUserTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.api = FakeApi()
        self.state = State(self.dir / "state.json")

    def tearDown(self):
        self.tmp.cleanup()

    def test_roles_created_with_permissions(self):
        roles = ensure_roles(self.api, self.state)
        for n in ("SHK", "WHK", "Aushilfe"):
            obj = self.api.tables["roles"][roles[n]]
            self.assertEqual(obj["permissions"], ["comment-create-all"])
        for n in ("Angestellte", "Lehrende"):
            obj = self.api.tables["roles"][roles[n]]
            self.assertEqual(sorted(obj["permissions"]), ["comment-create-all", "templates-manage"])
        self.assertEqual(self.api.tables["roles"][roles["Dienstkonto HSBI-Abgleich"]]["permissions"], ["access-api"])
        self.assertEqual(self.api.tables["roles"][roles["Zugangsdaten"]]["permissions"], [])
        self.assertEqual(self.api.tables["roles"][2]["permissions"], [])  # Editor unverändert
        self.assertEqual(roles["Editor"], 2)
        self.assertFalse(self.api.by_name("roles", "Öffentlichkeitsarbeit"))

    def test_roles_get_comment_permission_on_rerun(self):
        roles = ensure_roles(self.api, self.state)
        self.api.tables["roles"][roles["SHK"]]["permissions"] = []
        self.api.tables["roles"][roles["Lehrende"]]["permissions"] = []
        ensure_roles(self.api, self.state)
        self.assertIn("comment-create-all", self.api.tables["roles"][roles["SHK"]]["permissions"])
        self.assertIn("templates-manage", self.api.tables["roles"][roles["Lehrende"]]["permissions"])

    def test_foreign_role_not_modified(self):
        self.api.seed("roles", display_name="SHK", permissions=[])
        with self.assertRaises(OwnershipError):
            ensure_roles(self.api, self.state)
        self.assertEqual(self.api.count("PUT", "/roles"), 0)
        self.assertEqual(self.api.by_name("roles", "SHK")[0]["permissions"], [])

    def test_missing_builtin_role_raises(self):
        del self.api.tables["roles"][5]
        with self.assertRaises(ConfigError) as ctx:
            ensure_roles(self.api, self.state)
        self.assertIn("Dienstkonto Video-Konverter", str(ctx.exception))

    def test_users_creds_written_600(self):
        roles = ensure_roles(self.api, self.state)
        creds = self.dir / "creds.json"
        ensure_users(self.api, self.state, roles, creds)
        self.assertEqual(oct(os.stat(creds).st_mode & 0o777), "0o600")
        data = json.loads(creds.read_text())
        self.assertEqual(set(data), {u["email"] for u in C.USERS})
        sam = next(u for u in self.api.tables["users"].values() if u["email"] == "sam.shk@beispiel.test")
        self.assertEqual(sorted(sam["roles"]), sorted([roles["Viewer"], roles["SHK"]]))
        self.assertFalse(sam["send_invite"])
        self.assertEqual(data["sam.shk@beispiel.test"]["name"], "Sam SHK")
        self.assertGreaterEqual(len(data["sam.shk@beispiel.test"]["password"]), 16)

    def test_second_run_keeps_passwords(self):
        roles = ensure_roles(self.api, self.state)
        creds = self.dir / "creds.json"
        ensure_users(self.api, self.state, roles, creds)
        first = creds.read_text()
        ensure_users(self.api, self.state, roles, creds)
        self.assertEqual(creds.read_text(), first)
        self.assertEqual(self.api.count("POST", "/users"), len(C.USERS))

    def test_lost_creds_resets_password(self):
        roles = ensure_roles(self.api, self.state)
        creds = self.dir / "creds.json"
        ensure_users(self.api, self.state, roles, creds)
        creds.unlink()
        puts = self.api.count("PUT", "/users")
        ensure_users(self.api, self.state, roles, creds)
        self.assertEqual(self.api.count("PUT", "/users"), puts + len(C.USERS))
        self.assertEqual(self.api.count("POST", "/users"), len(C.USERS))

    def test_fresh_users_no_extra_put(self):
        roles = ensure_roles(self.api, self.state)
        ensure_users(self.api, self.state, roles, self.dir / "creds.json")
        self.assertEqual(self.api.count("PUT", "/users"), 0)

    def test_internal_book_protected_before_content(self):
        from permissions import protector
        roles = ensure_roles(self.api, self.state)
        build(self.api, self.state, C.SHELVES, structure_only=False, base_url="http://wiki.test",
              protect=protector(self.api, roles))
        shk = self.state.get("book:SHK")
        org = self.state.get("shelf:Organisation")
        perm_idx = self.api.calls.index(("PUT", f"/content-permissions/book/{shk}"))
        first_child = next(i for i, c in enumerate(self.api.calls)
                           if c[0] == "POST" and c[1] in ("/chapters", "/pages") and i > self.api.calls.index(("POST", "/books")))
        shk_create = [i for i, c in enumerate(self.api.calls) if c == ("POST", "/books")]
        # Rechte stehen direkt nach dem Anlegen des Buchs, vor dessen erstem Kapitel
        self.assertTrue(any(i < perm_idx for i in shk_create))
        chapters_after = [i for i, c in enumerate(self.api.calls) if c == ("POST", "/chapters") and i > perm_idx]
        shk_chapters = [c for c in self.api.tables["chapters"].values() if c["book_id"] == shk]
        self.assertTrue(chapters_after)
        self.assertEqual(self.api.permissions[f"/content-permissions/book/{shk}"],
                         internal_permissions("SHK", roles))
        self.assertEqual(as_map(self.api.permissions[f"/content-permissions/bookshelf/{org}"]),
                         as_map(shelf_permissions(roles, "Organisation")))
        zd = self.state.get("book:Zugangsdaten")
        self.assertEqual(as_map(self.api.permissions[f"/content-permissions/book/{zd}"]), {roles["Zugangsdaten"]: ALL})
        # Zugangsdaten sind geschützt, bevor die erste Seite existiert
        zd_perm = self.api.calls.index(("PUT", f"/content-permissions/book/{zd}"))
        self.assertEqual(self.api.calls[zd_perm - 1], ("POST", "/books"))  # Rechte direkt nach dem Anlegen
        first_post = next(c for c in self.api.calls[zd_perm:] if c[0] == "POST")
        self.assertEqual(first_post, ("POST", "/chapters"))  # vor jedem Inhalt
        # kein Kapitel des Buchs SHK existierte vor dem Rechte-PUT
        posts_before = sum(1 for i, c in enumerate(self.api.calls[:perm_idx]) if c == ("POST", "/chapters"))
        other_books_chapters = sum(len(b.chapters) for s_ in C.SHELVES for b in s_.books
                                   if b.name not in ("SHK", "WHK", "Aushilfen"))
        self.assertLessEqual(posts_before, other_books_chapters)
        self.assertEqual(len(shk_chapters), 6)

    def test_apply_permissions_sets_books_and_shelf(self):
        build(self.api, self.state, C.SHELVES, structure_only=True, base_url="http://wiki.test")
        roles = ensure_roles(self.api, self.state)
        apply_permissions(self.api, self.state, roles)
        shk = self.state.get("book:SHK")
        org = self.state.get("shelf:Organisation")
        self.assertEqual(as_map(self.api.permissions[f"/content-permissions/book/{shk}"]),
                         as_map(internal_permissions("SHK", roles)))
        self.assertEqual(as_map(self.api.permissions[f"/content-permissions/bookshelf/{org}"]),
                         as_map(shelf_permissions(roles, "Organisation")))
        pers = self.state.get("shelf:Personalangelegenheiten")
        self.assertEqual(as_map(self.api.permissions[f"/content-permissions/bookshelf/{pers}"]),
                         as_map(shelf_permissions(roles, "Personalangelegenheiten")))
        self.assertEqual(as_map(self.api.permissions[f"/content-permissions/book/{self.state.get('book:Zugangsdaten')}"]),
                         {roles["Zugangsdaten"]: ALL})
        atkp = self.state.get(f"shelf:{C.ATKP_SHELF}")
        self.assertNotIn(f"/content-permissions/bookshelf/{atkp}", self.api.permissions)  # öffentlich
        public = self.state.get("book:Objektwerkstatt")
        self.assertNotIn(f"/content-permissions/book/{public}", self.api.permissions)


if __name__ == "__main__":
    unittest.main()
