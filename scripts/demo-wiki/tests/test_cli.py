import subprocess
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent


class CliTests(unittest.TestCase):
    def test_cli_error_exit_code(self):
        r = subprocess.run([sys.executable, str(HERE / "demo_wiki.py"), "--env", "/nonexistent/.env"],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)
        self.assertIn("Konfigurationsdatei fehlt", r.stderr)
        self.assertNotIn("Traceback", r.stderr)

    def test_unexpected_errors_exit_2_without_traceback(self):
        import io
        import json
        from contextlib import redirect_stderr
        from unittest import mock
        sys.path.insert(0, str(HERE))
        import demo_wiki
        for exc in (RuntimeError("Anmeldung fehlgeschlagen"), ValueError("CSRF"), OSError("down"),
                    json.JSONDecodeError("x", "doc", 0)):
            buf = io.StringIO()
            with mock.patch.object(demo_wiki, "run", side_effect=exc), redirect_stderr(buf):
                self.assertEqual(demo_wiki.main([]), 2)
            self.assertIn("Fehler", buf.getvalue())
            self.assertNotIn("Traceback", buf.getvalue())

    def test_cli_help(self):
        r = subprocess.run([sys.executable, str(HERE / "demo_wiki.py"), "--help"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0)
        for opt in ("--nur-struktur", "--reset", "--nur-pruefen", "--fonts", "--env"):
            self.assertIn(opt, r.stdout)


if __name__ == "__main__":
    unittest.main()
