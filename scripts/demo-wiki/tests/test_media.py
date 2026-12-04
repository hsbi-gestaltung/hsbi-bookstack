import tempfile
import unittest
from pathlib import Path
from unittest import mock

import content as C
import media
from build import State, build
from tests.fake_api import FakeApi


def all_media_ids():
    for s in C.SHELVES:
        for b in s.books:
            for ch in b.chapters:
                for p in ch.pages:
                    yield from p.media
            for p in b.pages:
                yield from p.media


class MediaTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.api = FakeApi()
        self.state = State(self.dir / "state.json")
        self.pages = {}
        build(self.api, self.state, C.SHELVES, structure_only=False, base_url="http://wiki.test",
              pages_out=self.pages)
        # Platzhalter-Dateien statt echter Medien
        self.media_dir = self.dir / "media"
        self.media_dir.mkdir()
        for m in media.MEDIA.values():
            (self.media_dir / m["file"]).write_bytes(b"x")

    def tearDown(self):
        self.tmp.cleanup()

    def test_media_ids_referenced_exist(self):
        ids = list(all_media_ids())
        self.assertTrue(ids)
        for i in ids:
            self.assertIn(i, media.MEDIA)

    def test_exactly_one_hevc_mov(self):
        hevc = [m for m in media.MEDIA.values() if m.get("codec") == "hevc"]
        self.assertEqual(len(hevc), 1)
        self.assertTrue(hevc[0]["file"].endswith(".mov"))

    def test_every_device_page_has_pdf_and_video(self):
        for s in C.SHELVES:
            for b in s.books:
                for ch in b.chapters:
                    for p in ch.pages:
                        if p.media and ch.name == "Geräte":
                            kinds = {media.MEDIA[i]["kind"] for i in p.media}
                            self.assertEqual(kinds, {"video", "pdf"}, p.name)

    def test_missing_tools_skips_media(self):
        logs = []
        with mock.patch.object(media, "tools_available", return_value=False):
            n = media.add_media(self.api, self.state, self.pages, self.media_dir, None, logs.append)
        self.assertEqual(n, 0)
        self.assertEqual(self.api.count("UPLOAD"), 0)
        self.assertTrue(any("Medien übersprungen" in l for l in logs))

    def test_attach_uploads_all(self):
        with mock.patch.object(media, "tools_available", return_value=True), \
             mock.patch.object(media, "generate", return_value=[]):
            n = media.add_media(self.api, self.state, self.pages, self.media_dir, None, lambda *_: None)
        expected = len(list(all_media_ids()))
        self.assertEqual(n, expected)
        self.assertEqual(len(self.api.tables["attachments"]), expected)
        laser = next(pid for k, (pid, p) in self.pages.items() if p.name == "Lasercutter")
        files = [a["file"] for a in self.api.tables["attachments"].values() if a["uploaded_to"] == laser]
        self.assertIn("objekt-laser-2.mov", files)

    def test_reuploads_when_page_was_recreated(self):
        key, (pid, page) = next((k, v) for k, v in self.pages.items() if v[1].name == "Bandsäge")
        att = self.api.post("/attachments", {"name": "alt", "uploaded_to": 99999})
        for f in ("objekt-bandsaege-1.mp4", "objekt-bandsaege.pdf"):
            self.state.set(f"attachment:{key}/{f}", att["id"])
        n = media.attach_media(self.api, self.state, pid, key, page.media, self.media_dir)
        self.assertEqual(n, 2)
        self.assertEqual(sorted(a["file"] for a in self.api.tables["attachments"].values()
                                if a["uploaded_to"] == pid), ["objekt-bandsaege-1.mp4", "objekt-bandsaege.pdf"])

    def test_generation_error_warns_and_continues(self):
        import subprocess
        logs = []
        with mock.patch.object(media, "tools_available", return_value=True), \
             mock.patch.object(media, "generate", side_effect=subprocess.CalledProcessError(1, "ffmpeg")):
            n = media.add_media(self.api, self.state, self.pages, self.media_dir, None, logs.append)
        self.assertEqual(n, 0)
        self.assertTrue(any("Medien übersprungen" in l for l in logs))

    def test_attach_idempotent(self):
        with mock.patch.object(media, "tools_available", return_value=True), \
             mock.patch.object(media, "generate", return_value=[]):
            media.add_media(self.api, self.state, self.pages, self.media_dir, None, lambda *_: None)
            uploads = self.api.count("UPLOAD")
            n = media.add_media(self.api, self.state, self.pages, self.media_dir, None, lambda *_: None)
        self.assertEqual(n, 0)
        self.assertEqual(self.api.count("UPLOAD"), uploads)


if __name__ == "__main__":
    unittest.main()
