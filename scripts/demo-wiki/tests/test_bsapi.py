import json
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from bsapi import Api, ApiError, ConfigError, load_env


class _Handler(BaseHTTPRequestHandler):
    seen = []

    def log_message(self, *args):
        pass

    def _reply(self, status, payload):
        body = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    limited = 0

    def do_GET(self):
        _Handler.seen.append(("GET", self.path, dict(self.headers), b""))
        if self.path.startswith("/api/limited"):
            if _Handler.limited < 2:
                _Handler.limited += 1
                body = b'{"error":{"code":429}}'
                self.send_response(429)
                self.send_header("Retry-After", "0")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            return self._reply(200, {"ok": "after-retry"})
        if self.path.startswith("/api/denied"):
            return self._reply(401, {"error": {"message": "nope"}})
        if self.path.startswith("/api/items"):
            offset = 0
            if "offset=" in self.path:
                offset = int(self.path.split("offset=")[1].split("&")[0])
            data = [{"id": i} for i in range(1, 4)][offset:offset + 2]
            return self._reply(200, {"data": data, "total": 3})
        return self._reply(200, {"ok": True})

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(length)
        _Handler.seen.append(("POST", self.path, dict(self.headers), body))
        return self._reply(200, {"id": 7})


class ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = HTTPServer(("127.0.0.1", 0), _Handler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = f"http://127.0.0.1:{cls.server.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def setUp(self):
        _Handler.seen.clear()
        self.api = Api(self.base, "a", "b")

    def test_auth_header(self):
        self.api.get("/system")
        self.assertEqual(_Handler.seen[0][2]["Authorization"], "Token a:b")
        self.assertEqual(_Handler.seen[0][1], "/api/system")

    def test_http_401_raises_api_error(self):
        with self.assertRaises(ApiError) as ctx:
            self.api.get("/denied")
        self.assertEqual(ctx.exception.status, 401)
        self.assertIn("Token", str(ctx.exception))

    def test_rate_limit_retries(self):
        _Handler.limited = 0
        self.assertEqual(self.api.get("/limited"), {"ok": "after-retry"})
        self.assertEqual(len(_Handler.seen), 3)

    def test_unreachable_raises_api_error(self):
        api = Api("http://127.0.0.1:1", "a", "b")
        with self.assertRaises(ApiError) as ctx:
            api.get("/system")
        self.assertEqual(ctx.exception.status, 0)
        self.assertIn("nicht erreichbar", str(ctx.exception))

    def test_list_pages_through_offset(self):
        items = self.api.list("/items", {"name": "x"})
        self.assertEqual([i["id"] for i in items], [1, 2, 3])
        self.assertIn("filter%5Bname%5D=x", _Handler.seen[0][1])

    def test_upload_multipart(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "clip.mp4"
            f.write_bytes(b"\x00\x01video")
            res = self.api.upload("/attachments", {"name": "Clip", "uploaded_to": 5}, f)
        self.assertEqual(res["id"], 7)
        method, path, headers, body = _Handler.seen[0]
        self.assertTrue(headers["Content-Type"].startswith("multipart/form-data; boundary="))
        self.assertIn(b'name="uploaded_to"', body)
        self.assertIn(b'filename="clip.mp4"', body)
        self.assertIn(b"\x00\x01video", body)


class EnvTests(unittest.TestCase):
    def test_missing_env_message(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / ".env"
            p.write_text("BOOKSTACK_URL=http://x\nBOOKSTACK_TOKEN_ID=a\n")
            with self.assertRaises(ConfigError) as ctx:
                load_env(p)
        self.assertIn("BOOKSTACK_TOKEN_SECRET", str(ctx.exception))

    def test_missing_env_file(self):
        with self.assertRaises(ConfigError) as ctx:
            load_env(Path("/nonexistent/.env"))
        self.assertIn(".env", str(ctx.exception))

    def test_load_env_values(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / ".env"
            p.write_text("# c\nBOOKSTACK_URL=http://x/\nBOOKSTACK_TOKEN_ID=a\nBOOKSTACK_TOKEN_SECRET=b\n")
            env = load_env(p)
        self.assertEqual(env["BOOKSTACK_URL"], "http://x")
        self.assertEqual(env["BOOKSTACK_TOKEN_SECRET"], "b")


if __name__ == "__main__":
    unittest.main()
