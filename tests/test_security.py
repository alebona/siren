# -*- coding: utf-8 -*-
"""Every secret here is made up."""
import io
import json
import os
import shutil
import stat
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from unittest import mock

from siren import core, http_client, projects, redact, siren, snippets


class Folder(unittest.TestCase):
    def setUp(self):
        self.folder = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.folder, True)
        clean = mock.patch.dict(os.environ)
        clean.start()
        self.addCleanup(clean.stop)
        for name in core._HOSTED + core._ENVIRONMENTS + ("SIREN_ENABLED", core.EDITOR_EVENTS_ENV, projects.PROJECTS_ENV):
            os.environ.pop(name, None)

    def path(self, *parts):
        return os.path.join(self.folder, *parts)


class TestNames(unittest.TestCase):
    def test_short_words_only_as_the_last_part(self):
        for name in ("user_pass", "pw", "form.pin", "cvv", "auth", "chave", "chave_pix", "cliente.cpf", "userPass",
                     "card_number", "db_dsn", "numero_cartao"):
            self.assertTrue(redact.looks_secret(name), name)
        for name in ("passed", "pin_id", "spin", "author", "authors", "passo", "chaveiro", "coauth0r", "total", "compass"):
            self.assertFalse(redact.looks_secret(name), name)

    def test_a_pass_statement_hides_nothing(self):
        with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False) as f:
            f.write("siren(\n    total)\nif x:\n    pass\nelse: pass\n")
        self.addCleanup(os.remove, f.name)
        event = {"file": f.name, "line": 1, "name": "?", "value": "42", "label": None}
        self.assertEqual(redact.redact_event(event)["value"], "42")


class TestShapes(unittest.TestCase):
    def test_keys_of_known_services(self):
        for text in (
            "123456789:AA" + "Fict1cio" * 4, "SG." + "a1B2c3" * 4 + "." + "d4E5f6" * 7, "re_" + "a1B2c3d4" * 4,
            "APP_USR-1234567890-123456-" + "ab12" * 8, "hf_" + "a1B2" * 8, "npm_" + "a1B2" * 9, "ya29." + "a1B2" * 9,
            "GOCSPX-" + "a1B2" * 7, "EAA" + "a1B2" * 12, "https://hooks.slack.com/services/T0/B0/" + "a1B2" * 6,
            "sb_secret_" + "a1B2" * 6, "pbkdf2_sha256$600000$abc$def=", "https://api.telegram.org/bot123456789:AA" + "Fict1cio" * 4,
            "{'user': 'ana', 'pass': 'a1B2'}",
        ):
            shown = redact.redact_text(text)
            self.assertIn(redact.HIDDEN, shown, text)
            self.assertNotIn("a1B2", shown)

    def test_personal_data_is_masked_not_lost(self):
        self.assertEqual(redact.redact_text("ana.silva@exemplo.com.br"), "a***@exemplo.com.br")
        self.assertEqual(redact.redact_text("CPF 123.456.789-09, 12345678909"), "CPF ***.***.***-09, ***.***.***-09")
        self.assertEqual(redact.redact_text("4111 1111 1111 1111"), "**** 1111")

    def test_ordinary_values_are_kept(self):
        for text in ("12345678901", "1735570000000", "3.14159265358979", "2026-12-30 14:40:28", "R$ 1.234,56",
                     "4111 1111 1111 1112", "a @ b", "re_calculate_total_value", "61.198.164/0001-60", "0.12345678909"):
            self.assertEqual(redact.redact_text(text), text)

    def test_hiding_twice_changes_nothing(self):
        once = redact.redact_text("{'password': 'x', 'mail': 'ana@exemplo.com', 'n': '123.456.789-09'}")
        self.assertEqual(redact.redact_text(once), once)


class TestEventsFile(Folder):
    def run_siren(self, value, **kwargs):
        os.environ[core.EDITOR_EVENTS_ENV] = self.path("events.jsonl")
        with mock.patch("sys.stdout", new_callable=io.StringIO) as out, mock.patch("sys.stderr", new_callable=io.StringIO) as err:
            password = value
            self.assertEqual(siren(password, **kwargs), value)
        return out.getvalue(), err.getvalue()

    def events(self):
        return io.open(self.path("events.jsonl"), encoding="utf-8").read() if os.path.exists(self.path("events.jsonl")) else ""

    def test_the_secret_never_reaches_the_file(self):
        out, _ = self.run_siren("hunter2")
        self.assertIn("hunter2", out)  # the user's own terminal shows it
        self.assertNotIn("hunter2", self.events())
        self.assertIn(redact.HIDDEN, self.events())

    def test_the_file_has_a_limit(self):
        with mock.patch.object(core, "MAX_EVENTS_FILE", 100):
            for _ in range(5):
                self.run_siren("x")
        self.assertEqual(len(self.events().splitlines()), 1)

    def test_off_in_production(self):
        for name, value in (("DJANGO_ENV", "production"), ("ENV", "Prod"), ("DYNO", "web.1"), ("SIREN_ENABLED", "0")):
            with mock.patch.dict(os.environ, {name: value}), mock.patch.object(core, "_warned_production", False):
                out, err = self.run_siren("hunter2")
            self.assertEqual((out, self.events()), ("", ""), name)
            self.assertEqual(name in err, name != "SIREN_ENABLED")

    def test_can_be_kept_on(self):
        os.environ.update(ENV="production", SIREN_ENABLED="1")
        self.assertIn("hunter2", self.run_siren("hunter2")[0])


class TestProjects(Folder):
    def test_each_project_has_its_own_values(self):
        for name in ("loja", "loja-2", "loja/api"):
            os.makedirs(self.path(*name.split("/")))
        with io.open(self.path("projects.json"), "w", encoding="utf-8") as f:
            f.write(json.dumps({self.path("loja"): "A", self.path("loja-2"): "B"}))
        os.environ[projects.PROJECTS_ENV] = self.path("projects.json")
        self.assertEqual([projects.events_for(self.path(n)) for n in ("loja", "loja/api", "loja-2")], ["A", "A", "B"])
        self.assertIsNone(projects.events_for(self.folder))
        projects.choose_events([self.path("loja")])
        self.assertEqual(os.environ[core.EDITOR_EVENTS_ENV], "A")
        projects.choose_events()  # already chosen
        self.assertEqual(os.environ[core.EDITOR_EVENTS_ENV], "A")
        projects.choose_events([self.path("loja-2")])  # what the AI connection does with --root
        self.assertEqual(os.environ[core.EDITOR_EVENTS_ENV], "B")


class TestFiles(Folder):
    def setUp(self):
        super().setUp()
        for module, name in ((snippets, "_snippets_dir"), (http_client, "_collections_dir")):
            patcher = mock.patch.object(module, name, return_value=self.path("home"))
            patcher.start()
            self.addCleanup(patcher.stop)
        os.mkdir(self.path("home"))

    def test_names_stay_in_their_folder(self):
        with io.open(self.path("in.json"), "w", encoding="utf-8") as f:
            f.write(json.dumps({"../out": {"content": "x"}, "ok": {"content": "y"}}))
        self.assertEqual(snippets.import_snippets(self.path("in.json"), force=True), {"imported": 1, "skipped": ["../out"]})
        self.assertFalse(os.path.exists(self.path("out.txt")))
        with self.assertRaises(ValueError):
            http_client.save_collection("../out", "GET", "http://x")

    @unittest.skipIf(sys.platform == "win32", "Windows protects the whole home folder")
    def test_saved_requests_are_private(self):
        http_client.save_collection("r", "GET", "http://x", {"Authorization": "Bearer hunter2"})
        self.assertEqual(stat.S_IMODE(os.stat(self.path("home", "r.json")).st_mode), 0o600)


class TestRedirects(unittest.TestCase):
    def setUp(self):
        self.got = got = []

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                got.append(dict(self.headers))
                self.send_response(302 if self.path.startswith("/to/") else 200)
                if self.path.startswith("/to/"):
                    self.send_header("Location", "http://127.0.0.1:%s/end" % self.path[4:])
                self.end_headers()

            def log_message(self, *args):
                pass

        self.ports = []
        for _ in range(2):
            server = HTTPServer(("127.0.0.1", 0), Handler)
            threading.Thread(target=server.serve_forever, daemon=True).start()
            self.addCleanup(server.server_close)
            self.addCleanup(server.shutdown)
            self.ports.append(server.server_address[1])

    def test_credentials_stay_with_their_site(self):
        headers = {"Authorization": "Bearer hunter2", "X-Api-Key": "hunter2", "Cookie": "hunter2", "Accept": "text/plain"}
        first, other = self.ports
        http_client.send("GET", "http://127.0.0.1:%d/to/%d" % (first, other), headers)
        self.assertNotIn("hunter2", str(self.got[-1]))
        self.assertEqual(self.got[-1]["Accept"], "text/plain")
        http_client.send("GET", "http://127.0.0.1:%d/to/%d" % (first, first), headers)
        self.assertIn("hunter2", str(self.got[-1]))

    def test_only_web_addresses(self):
        with self.assertRaises(ValueError):
            http_client.send("GET", "file:///etc/hostname")


if __name__ == "__main__":
    unittest.main()
