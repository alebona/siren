"""Siren Pro is loaded only when the editor says where it is, and can't break a program."""
import json
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


@unittest.skipIf(sys.version_info < (3, 8), "Siren Pro needs Python 3.8")
class TestProHook(unittest.TestCase):
    def loaded(self, source, named=True, beside=False, code=None):
        with tempfile.TemporaryDirectory() as folder:
            package = os.path.join(folder, "siren_pro")
            os.mkdir(package)
            with open(os.path.join(package, "__init__.py"), "w") as f:
                f.write(source)
            env = dict(os.environ, PYTHONPATH=ROOT)
            for name in ("SIREN_PRO", "SIREN_PRO_STATE", "SIREN_VSCODE_EVENTS"):
                env.pop(name, None)
            if named:
                env["SIREN_PRO"] = folder
            if beside:  # a program started outside the editor
                env["SIREN_VSCODE_EVENTS"] = os.path.join(folder, "events.jsonl")
                with open(os.path.join(folder, "pro.json"), "w") as f:
                    json.dump(beside, f) if beside is not True else json.dump({"python": folder, "state": "s"}, f)
            code = code or "import siren, sys; print('siren_pro' in sys.modules)"
            result = subprocess.run([sys.executable, "-c", code], env=env, cwd=ROOT, capture_output=True, text=True)
        self.assertEqual((result.returncode, result.stderr), (0, ""))
        return result.stdout.strip()

    def test_loads_when_named(self):
        self.assertEqual(self.loaded(""), "True")

    def test_loads_when_the_project_says_where_it_is(self):
        self.assertEqual(self.loaded("", named=False, beside=True), "True")
        for damaged in ([], {"python": 1}, {"state": "s"}):
            self.assertEqual(self.loaded("", named=False, beside=damaged or [1]), "False")

    def test_assistants_get_its_tools_only_with_it(self):
        code = "import siren.mcp as m; print(sorted(set(m._tools()) - set(m.TOOLS)), len(m.TOOLS))"
        source = "import sys, types; a = types.ModuleType('siren_pro.assistant'); sys.modules[a.__name__] = a; assistant = a; "
        self.assertEqual(self.loaded(source + "a.tools = lambda folder: {'more': {}, 'siren_values': 'never'}", named=False, beside=True, code=code), "['more'] 4")
        self.assertEqual(self.loaded(source + "a.tools = lambda folder: 1 / 0", named=False, beside=True, code=code), "[] 4")
        self.assertEqual(self.loaded("", named=False, code=code), "[] 4")

    def test_nothing_happens_without_it(self):
        self.assertEqual(self.loaded("", named=False), "False")

    def test_a_broken_pro_does_not_break_the_program(self):
        self.assertEqual(self.loaded("raise RuntimeError('broken')"), "False")
