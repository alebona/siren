# -*- coding: utf-8 -*-
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

from siren import mcp, redact, snippets, values

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def event(name, value, line=1, **more):
    return dict({"file": "/none.py", "line": line, "name": name, "value": value, "label": None, "ts": "t"}, **more)


class TestRedact(unittest.TestCase):
    def test_secret_names_hide_the_whole_value(self):
        for name in ("password", "db_password", "senha", "API_KEY", "apiKey", "signingKey", "signing_key", "key",
                     "settings.SECRET_KEY", "authToken", "contraseña", "DATABASE_URL"):
            out = redact.redact_event(event(name, "hunter2", summary="hunter2"))
            self.assertNotIn("hunter2", json.dumps(out), name)

    def test_ordinary_names_are_kept(self):
        for name in ("total", "monkey", "keyboard", "d.keys()", "user", "?"):
            self.assertEqual(redact.redact_event(event(name, "42"))["value"], "42", name)

    def test_secrets_inside_values(self):
        for text in (
            "{'user': 'ana', 'password': 'hunter2'}",
            "{'api_key': ['hunter2', 'x']}",
            '{"token": "hunter2"}',
            '"{\\"token\\": \\"hunter2\\"}"',
            "User(name='ana', password='it\\'s hunter2')",
            "Calling login(user=ana, password=hunter2)",
            "password: 'x' -> 'hunter2'",
            "[('password', 'hunter2')]",
            "{'password': 'hunter2 cut off",
            "{'Authorization': 'Basic hunter2hunter2'}",
            "postgres://ana:hunter2@host/db",
            "Bearer hunter2hunter2",
            "-----BEGIN RSA PRIVATE KEY-----\nhunter2\n-----END RSA PRIVATE KEY-----",
            "ghp_hunter2hunter2hunter2",
        ):
            self.assertNotIn("hunter2", redact.redact_text(text), text)
        self.assertEqual(redact.redact_text("{'user': 'ana', 'total': 3}"), "{'user': 'ana', 'total': 3}")

    def test_long_values_are_quick(self):
        # Unanchored patterns took minutes on a long run of ordinary letters.
        start = time.time()
        for text in ("b" * 20000, "a." * 10000, "a-key" * 4000, "\\" * 20000):
            redact.redact_text(text)
        self.assertLess(time.time() - start, 5)

    def test_code_keeps_what_is_not_a_literal(self):
        code = 'password = os.environ["PASSWORD"]\ndef login(password: str): pass'
        self.assertEqual(redact.redact_text(code, code=True), code)
        self.assertNotIn("hunter2", redact.redact_text('PASSWORD = "hunter2"', code=True))
        self.assertNotIn("hunter2", redact.redact_text('os.environ["PASSWORD"] = "hunter2"', code=True))
        self.assertNotIn("hunter2", redact.redact_text('dict(password="hunter2")', code=True))

    def test_calls_whose_name_is_wrong_are_checked_in_the_source(self):
        # Siren names every call on a line after the first one.
        folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, folder)
        path = os.path.join(folder, "a.py")
        with io.open(path, "w", encoding="utf-8") as f:
            f.write(u"siren(user); siren(password)\nsiren(\n    'x', password)\nsiren(a); siren(b)\n")
        self.assertEqual(redact.redact_event(event("user", "hunter2", file=path))["value"], redact.HIDDEN)
        self.assertEqual(redact.redact_event(event("?", "hunter2", 2, file=path))["value"], redact.HIDDEN)
        self.assertEqual(redact.redact_event(event("a", "1", 4, file=path))["value"], "1")


class TestMcp(unittest.TestCase):
    def setUp(self):
        self.root = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root)
        self.events = os.path.join(self.root, "events.jsonl")
        env = mock.patch.dict(os.environ, {"SIREN_VSCODE_EVENTS": self.events})
        env.start()
        self.addCleanup(env.stop)
        home = mock.patch.object(snippets, "_snippets_dir", return_value=self.write("home/x.txt", "")[: -len("/x.txt")])
        home.start()
        self.addCleanup(home.stop)
        os.remove(os.path.join(self.root, "home", "x.txt"))

    def write(self, name, text):
        path = os.path.join(self.root, *name.split("/"))
        if not os.path.isdir(os.path.dirname(path)):
            os.makedirs(os.path.dirname(path))
        with io.open(path, "w", encoding="utf-8") as f:
            f.write(text)
        return path

    def call(self, tool, **args):
        result = mcp.call_tool(self.root, tool, args)
        return result["content"][0]["text"], result["isError"]

    def test_values_hidden_filtered_and_limited(self):
        events = [event("total", str(i), i, file=os.path.join(self.root, "views.py")) for i in range(1, 31)]
        events.append(event("password", "hunter2", file=os.path.join(self.root, "old_views.py")))
        self.write("events.jsonl", u"".join(json.dumps(e) + "\n" for e in events))
        text, failed = self.call("siren_values")
        self.assertFalse(failed)
        self.assertEqual(len(text.splitlines()), 20)
        self.assertNotIn("hunter2", text)
        text, _ = self.call("siren_values", file="views.py", limit=1000)
        self.assertEqual(len(text.splitlines()), 30)
        self.assertNotIn("password", text)

    def test_a_secret_past_the_cut_and_a_long_answer(self):
        long = "{'password': '%shunter2'}" % ("a" * 990)
        self.write("events.jsonl", json.dumps(event("d", long)) + "\n" + (json.dumps(event("x", "b" * 5000)) + "\n") * 100)
        text, _ = self.call("siren_values", limit=100)
        self.assertLessEqual(len(text), mcp.MAX_TEXT + 100)
        self.assertNotIn("aaaa", text)

    def test_not_enabled(self):
        with mock.patch.dict(os.environ):
            del os.environ["SIREN_VSCODE_EVENTS"]
            self.assertTrue(self.call("siren_values")[1])

    def test_quality_stays_inside_the_project(self):
        self.write("app/a.py", "import os\n")
        text, failed = self.call("siren_quality")
        self.assertFalse(failed)
        self.assertIn(os.path.join("app", "a.py") + ":1  'os' is imported but never used", text)
        for path in ("..", "/etc", "app/../../x"):
            self.assertTrue(self.call("siren_quality", path=path)[1], path)

    def test_snippets(self):
        self.write("home/connect.txt", 'PASSWORD = "hunter2"\nconnect(PASSWORD)\n')
        self.write("secret.txt", "hunter2")
        self.assertEqual(self.call("siren_snippets", search="connect")[0], "connect")
        text, _ = self.call("siren_snippets", name="connect")
        self.assertIn("connect(PASSWORD)", text)
        self.assertNotIn("hunter2", text)
        self.assertTrue(self.call("siren_snippets", name="../secret")[1])

    def test_env_never_returns_values_or_the_names_only_in_env(self):
        self.write(".env.example", "A=\nB=example-b\nC=\n")
        self.write(".env", 'A=hunter2\nPEM="-----BEGIN\nhunter2hunter2==\n-----END"\nEXTRA=hunter2\n')
        text, failed = self.call("siren_env_missing")
        self.assertFalse(failed)
        self.assertEqual(text, "In .env.example but missing from .env: B, C")
        os.remove(os.path.join(self.root, ".env"))
        self.assertEqual(self.call("siren_env_missing")[0], "There is no .env file. Keys in .env.example: A, B, C")

    def test_unexpected_error_does_not_quote_data(self):
        with mock.patch.object(mcp, "read_events", side_effect=ValueError("hunter2")):
            self.write("events.jsonl", "")
            text, failed = self.call("siren_values")
        self.assertTrue(failed)
        self.assertNotIn("hunter2", text)

    def test_protocol_over_stdio(self):
        self.write("events.jsonl", json.dumps(event("nome", u"José")) + "\n")
        messages = [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
            {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "siren_values", "arguments": {}}},
            {"jsonrpc": "2.0", "id": 4, "method": "nope"},
        ]
        stdin = "".join(json.dumps(m) + "\n" for m in messages) + "not json\n"
        out = subprocess.run(
            [sys.executable, "-m", "siren.mcp", "--root", self.root], input=stdin.encode("utf-8"),
            stdout=subprocess.PIPE, cwd=ROOT, timeout=30, check=True).stdout.decode("utf-8")
        replies = [json.loads(line) for line in out.splitlines()]
        self.assertEqual([r["id"] for r in replies], [1, 2, 3, 4, None])
        self.assertEqual(replies[0]["result"]["protocolVersion"], "2025-06-18")
        self.assertEqual(len(replies[1]["result"]["tools"]), 4)
        self.assertIn(u"José", replies[2]["result"]["content"][0]["text"])
        self.assertEqual(replies[3]["error"]["code"], -32601)


class TestValuesHidesSecrets(unittest.TestCase):
    def test_hidden_unless_asked(self):
        fd, path = tempfile.mkstemp()
        self.addCleanup(os.remove, path)
        with io.open(fd, "w", encoding="utf-8") as f:
            f.write(json.dumps(event("password", "hunter2")) + u"\n")
        with mock.patch.dict(os.environ, {"SIREN_VSCODE_EVENTS": path}):
            for args, shown in (([], False), (["--json"], False), (["--show-secrets"], True)):
                with mock.patch("sys.stdout", new_callable=io.StringIO) as out:
                    values.main(args)
                self.assertEqual("hunter2" in out.getvalue(), shown, args)
