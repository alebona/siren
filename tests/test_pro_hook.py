"""Siren Pro is loaded only when SIREN_PRO names its folder, and can't break a program."""
import os
import subprocess
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def run(tmp_path, source, named=True):
    package = tmp_path / "siren_pro"
    package.mkdir()
    (package / "__init__.py").write_text(source)
    env = dict(os.environ, PYTHONPATH=ROOT)
    env.pop("SIREN_PRO", None)
    if named:
        env["SIREN_PRO"] = str(tmp_path)
    code = "import siren, sys; print('siren_pro' in sys.modules)"
    return subprocess.run([sys.executable, "-c", code], env=env, cwd=str(tmp_path.parent), capture_output=True, text=True)


@pytest.mark.skipif(sys.version_info < (3, 8), reason="Siren Pro needs Python 3.8")
@pytest.mark.parametrize(
    "source, named, loaded", [("", True, "True"), ("", False, "False"), ("raise RuntimeError('broken')", True, "False")]
)
def test_loads_pro_only_when_named(tmp_path, source, named, loaded):
    result = run(tmp_path, source, named)
    assert (result.returncode, result.stdout.strip(), result.stderr) == (0, loaded, "")
