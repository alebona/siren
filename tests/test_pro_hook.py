"""Siren Pro is loaded only when SIREN_PRO names its folder, and can't break a program."""
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


@unittest.skipIf(sys.version_info < (3, 8), "Siren Pro needs Python 3.8")
class TestProHook(unittest.TestCase):
    def loaded(self, source, named=True):
        with tempfile.TemporaryDirectory() as folder:
            package = os.path.join(folder, "siren_pro")
            os.mkdir(package)
            with open(os.path.join(package, "__init__.py"), "w") as f:
                f.write(source)
            env = dict(os.environ, PYTHONPATH=ROOT)
            env.pop("SIREN_PRO", None)
            if named:
                env["SIREN_PRO"] = folder
            code = "import siren, sys; print('siren_pro' in sys.modules)"
            result = subprocess.run([sys.executable, "-c", code], env=env, cwd=ROOT, capture_output=True, text=True)
        self.assertEqual((result.returncode, result.stderr), (0, ""))
        return result.stdout.strip()

    def test_loads_when_named(self):
        self.assertEqual(self.loaded(""), "True")

    def test_nothing_happens_without_it(self):
        self.assertEqual(self.loaded("", named=False), "False")

    def test_a_broken_pro_does_not_break_the_program(self):
        self.assertEqual(self.loaded("raise RuntimeError('broken')"), "False")
