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

    def test_checklist_error_exit_1_keeps_access_result(self):
        import io
        from contextlib import redirect_stdout
        from unittest import mock
        sys.path.insert(0, str(HERE))
        import check
        import checklist_check
        import demo_wiki
        args = demo_wiki.argparse.Namespace(env="x", reset=False, nur_pruefen=True)
        env = {"BOOKSTACK_URL": "http://x", "BOOKSTACK_TOKEN_ID": "i", "BOOKSTACK_TOKEN_SECRET": "s"}
        api = mock.Mock()
        api.get.return_value = {"version": "v"}
        import tempfile
        tmp = Path(tempfile.mkdtemp())
        buf = io.StringIO()
        with mock.patch.object(demo_wiki, "STATE_FILE", tmp / "state.json"), \
                mock.patch.object(demo_wiki, "CREDS_FILE", tmp / "creds.json"), \
                mock.patch.object(demo_wiki, "load_env", return_value=env), \
                mock.patch.object(demo_wiki, "Api", return_value=api), \
                mock.patch.object(check, "run_checks", return_value=([], True)), \
                mock.patch.object(check, "print_table", return_value=True), \
                mock.patch.object(checklist_check, "run_checklist_checks",
                                  side_effect=RuntimeError("Anmeldung als Jo WHK fehlgeschlagen")), \
                redirect_stdout(buf):
            self.assertEqual(demo_wiki.run(args), 1)
        out = buf.getvalue()
        self.assertIn("Prüfung: alles wie erwartet.", out)
        self.assertIn("Checklisten-Prüfung FEHLER: Anmeldung als Jo WHK fehlgeschlagen (ist HSBI_CHECKLISTEN aktiv?)", out)
        self.assertNotIn("Traceback", out)

    def test_cli_help(self):
        r = subprocess.run([sys.executable, str(HERE / "demo_wiki.py"), "--help"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0)
        for opt in ("--nur-struktur", "--reset", "--nur-pruefen", "--fonts", "--env"):
            self.assertIn(opt, r.stdout)


if __name__ == "__main__":
    unittest.main()
