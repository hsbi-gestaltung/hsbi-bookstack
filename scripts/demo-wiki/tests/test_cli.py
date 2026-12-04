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

    def test_cli_help(self):
        r = subprocess.run([sys.executable, str(HERE / "demo_wiki.py"), "--help"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0)
        for opt in ("--nur-struktur", "--reset", "--nur-pruefen", "--fonts", "--env"):
            self.assertIn(opt, r.stdout)


if __name__ == "__main__":
    unittest.main()
