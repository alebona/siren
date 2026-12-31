# -*- coding: utf-8 -*-
import io
import json
import os
import tempfile
import unittest
from unittest import mock

from siren import values

EVENTS = [
    {"file": os.path.abspath("app/views.py"), "line": 12, "name": "total", "value": "42", "label": None, "ts": "t"},
    {"file": os.path.abspath("app/models.py"), "line": 3, "name": "user", "value": "José", "label": "who", "ts": "t"},
    {"file": os.path.abspath("app/views.py"), "line": 20, "name": "items", "value": "[1, 2]", "label": None, "ts": "t"},
]


class TestValues(unittest.TestCase):
    def setUp(self):
        fd, self.path = tempfile.mkstemp(suffix=".jsonl")
        with io.open(fd, "w", encoding="utf-8") as f:
            for event in EVENTS:
                f.write(json.dumps(event, ensure_ascii=False) + "\n")
            f.write('{"half": ')  # a line still being written is skipped
        self.env = mock.patch.dict(os.environ, {"SIREN_VSCODE_EVENTS": self.path})
        self.env.start()

    def tearDown(self):
        self.env.stop()
        os.remove(self.path)

    def run_main(self, *args):
        with mock.patch("sys.stdout", new_callable=io.StringIO) as out:
            code = values.main(list(args))
        return code, out.getvalue()

    def test_lists_values_with_file_line_label(self):
        code, out = self.run_main()
        self.assertEqual(code, 0)
        lines = out.strip().splitlines()
        self.assertEqual(len(lines), 3)
        self.assertEqual(lines[0], os.path.join("app", "views.py") + ":12  total = 42")
        self.assertEqual(lines[1], os.path.join("app", "models.py") + ":3 [who]  user = José")

    def test_last_n_and_file_filter(self):
        _, out = self.run_main("-n", "1")
        self.assertIn("items = [1, 2]", out)
        self.assertNotIn("total", out)
        for name in ("views.py", "app/views.py", "./app/views.py", os.path.abspath("app/views.py")):
            _, out = self.run_main("--file", name)
            self.assertEqual(len(out.strip().splitlines()), 2, name)
        _, out = self.run_main("--file", "iews.py")  # as app.py used to bring myapp.py too
        self.assertNotIn("total", out)

    def test_json_for_agents(self):
        _, out = self.run_main("--json")
        data = json.loads(out)
        self.assertEqual([e["name"] for e in data], ["total", "user", "items"])

    def test_clear(self):
        code, _ = self.run_main("--clear")
        self.assertEqual(code, 0)
        _, out = self.run_main()
        self.assertIn("No values captured yet", out)

    def test_explains_when_not_set_up(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            code, out = self.run_main()
        self.assertEqual(code, 1)
        self.assertIn("Enable for This Python Environment", out)


if __name__ == "__main__":
    unittest.main()
