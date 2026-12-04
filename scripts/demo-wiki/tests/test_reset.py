import tempfile
import unittest
from pathlib import Path

import content as C
from build import State, build
from permissions import apply_permissions, ensure_roles, ensure_users
from reset import reset
from tests.fake_api import FakeApi


class ResetTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.api = FakeApi()
        self.cd = self.api.seed("books", name="CD-Test", description_html="x")
        self.foreign_user = self.api.seed("users", name="Echte Person", email="echt@beispiel.test")
        self.state = State(self.dir / "state.json")
        self.creds = self.dir / "creds.json"

    def tearDown(self):
        self.tmp.cleanup()

    def full_build(self):
        build(self.api, self.state, C.SHELVES, structure_only=False, base_url="http://wiki.test")
        roles = ensure_roles(self.api, self.state)
        apply_permissions(self.api, self.state, roles)
        ensure_users(self.api, self.state, roles, self.creds)

    def test_reset_only_owned(self):
        self.full_build()
        reset(self.api, self.state, self.creds)
        self.assertEqual(list(self.api.tables["books"]), [self.cd["id"]])
        self.assertEqual(list(self.api.tables["users"]), [self.foreign_user["id"]])
        self.assertEqual(self.api.tables["shelves"], {})
        self.assertEqual({r["display_name"] for r in self.api.tables["roles"].values()},
                         {"Admin", "Editor", "Viewer", "Public", "Dienstkonto Video-Konverter"})
        self.assertEqual(State(self.dir / "state.json").items(), [])
        self.assertFalse(self.creds.exists())

    def test_reset_keeps_role_with_foreign_member(self):
        self.full_build()
        shk = self.state.get("role:SHK")
        whk = self.state.get("role:WHK")
        self.api.tables["users"][self.foreign_user["id"]]["roles"] = [shk]
        reset(self.api, self.state, self.creds)
        self.assertIn(shk, self.api.tables["roles"])
        self.assertEqual(State(self.dir / "state.json").get("role:SHK"), shk)
        self.assertNotIn(whk, self.api.tables["roles"])

    def test_reset_ignores_404(self):
        self.full_build()
        bid = self.state.get("book:Rahmenlager")
        self.api.delete(f"/books/{bid}")
        reset(self.api, self.state, self.creds)
        self.assertEqual(self.api.tables["shelves"], {})

    def test_reset_order_users_before_roles(self):
        self.full_build()
        self.api.calls.clear()
        reset(self.api, self.state, self.creds)
        deletes = [p for m, p in self.api.calls if m == "DELETE"]
        last_user = max(i for i, p in enumerate(deletes) if p.startswith("/users/"))
        first_role = min(i for i, p in enumerate(deletes) if p.startswith("/roles/"))
        self.assertLess(last_user, first_role)

    def test_reset_skips_children_of_deleted_books(self):
        self.full_build()
        self.api.calls.clear()
        reset(self.api, self.state, self.creds)
        self.assertFalse([p for m, p in self.api.calls if m == "DELETE" and p.startswith("/pages/")])

    def test_reset_then_build_works(self):
        self.full_build()
        reset(self.api, self.state, self.creds)
        self.full_build()
        self.assertEqual(len(self.api.by_name("shelves", "Werkstätten")), 1)


if __name__ == "__main__":
    unittest.main()
