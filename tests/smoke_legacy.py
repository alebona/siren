# -*- coding: utf-8 -*-
"""
End-to-end smoke test of everything the VS Code extension asks of Python,
on a project that looks like a real legacy codebase: Python 2 syntax,
accented text, a coding declaration. Runs on Python 2.7 and 3 with only the
standard library (no pytest, no mock), as a script:

    python tests/smoke_legacy.py

Exits non-zero and prints what failed.
"""
from __future__ import print_function

import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import traceback

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUNTIME = os.path.join(ROOT, "vscode", "python")  # holds sitecustomize.py

LEGACY_MODULE = u'''# -*- coding: utf-8 -*-
from siren import siren


def reajustar(servicos, percentual):
    siren("Calculando preços reajustados de %d serviços..." % len(servicos))
    total = 0
    for s in servicos:
        siren(s)
    try:
        total = sum(s["preço"] for s in servicos) * (1 + percentual)
    except Exception, e:
        print "erro:", e
    print "total reajustado:", total
    return total
'''

RUNNABLE = u'''# -*- coding: utf-8 -*-
servicos = [{"nome": u"Manutenção", "preço": 10}, {"nome": "Limpeza", "preço": 5}]
siren("Calculando preços reajustados de %d serviços..." % len(servicos))
siren(u"texto unicode: ação", label="rótulo")
for s in servicos:
    siren(s)
siren(len(servicos), timeit=True)


@siren.trace
def aplicar(nome, descricao=u"ação"):
    return u"%s: %s" % (nome, descricao)


aplicar(u"Manutenção")


@siren.trace
def validar():
    raise ValueError(u"preço inválido")


try:
    validar()
except ValueError:
    pass
siren.diff({u"preço": 1, "nome": "ação"}, {u"preço": 2, "nome": "ação"})
print("fim")
'''

failures = []


def check(name):
    def wrap(fn):
        try:
            fn()
            print("  ok   " + name)
        except Exception:
            failures.append(name)
            print("  FAIL " + name)
            traceback.print_exc()
        return fn
    return wrap


def write(path, text):
    with io.open(path, "w", encoding="utf-8", newline="") as f:
        f.write(text)


def read(path):
    with io.open(path, encoding="utf-8", newline="") as f:
        return f.read()


def env_with(**extra):
    env = dict(os.environ)
    env.update(extra)
    env["PYTHONIOENCODING"] = "utf-8"
    return env


def run(args, cwd, env, stdin=None):
    proc = subprocess.Popen(
        args, cwd=cwd, env=env,
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    )
    out, err = proc.communicate(stdin)
    if proc.returncode != 0:
        raise AssertionError("exit %d\nstdout: %s\nstderr: %s" % (
            proc.returncode, out.decode("utf-8", "replace"), err.decode("utf-8", "replace")))
    return out.decode("utf-8"), err.decode("utf-8")


def bridge(op, args, cwd, env):
    out, _ = run([sys.executable, "-m", "siren._bridge"], cwd, env,
                 stdin=json.dumps({"op": op, "args": args}).encode("utf-8"))
    response = json.loads(out)
    if not response.get("ok"):
        raise AssertionError("bridge %s failed: %s" % (op, response.get("error")))
    return response["result"]


def main():
    work = tempfile.mkdtemp()
    home = os.path.join(work, "home")
    proj = os.path.join(work, "projeto")
    os.makedirs(home)
    os.makedirs(proj)
    events = os.path.join(work, "events.jsonl")
    # What the extension sets for terminals and debug sessions.
    # The repo root first, so `import siren` gets this checkout, not the copy
    # npm build leaves in vscode/python; sitecustomize comes from there.
    pythonpath = os.pathsep.join([ROOT, RUNTIME])
    env = env_with(PYTHONPATH=pythonpath, SIREN_VSCODE_EVENTS=events, HOME=home, USERPROFILE=home)
    print("Python %s" % sys.version.split()[0])

    @check("run a script that calls siren() with accents, no import (sitecustomize)")
    def _():
        script = os.path.join(proj, "rodar.py")
        write(script, RUNNABLE)
        out, err = run([sys.executable, script], proj, env)
        assert u"preços" in out, out
        assert u"Returned from aplicar" in out, out  # @siren.trace
        assert u"Exception in validar -> ValueError: preço inválido" in out, out
        assert u"(changed)" in out, out  # siren.diff
        assert out.rstrip().endswith(u"fim"), out  # the script ran to the end
        assert not err.strip(), err

    @check("each siren() call reports file, line and value to the editor")
    def _():
        lines = [json.loads(l) for l in read(events).splitlines() if l.strip()]
        assert len(lines) >= 5, lines
        first = lines[0]
        assert first["file"].endswith("rodar.py"), first
        assert first["line"] == 3, first
        assert u"preços" in first["value"], first
        labelled = [l for l in lines if l.get("label")]
        assert labelled and labelled[0]["label"] == u"rótulo", lines
        # Unicode text reads as itself, not u'a\xe7\xe3o' (Python 2's repr).
        assert labelled[0]["value"] == u"texto unicode: ação", labelled[0]

    @check("python -m siren.values shows what was captured (for AI assistants)")
    def _():
        out, _ = run([sys.executable, "-m", "siren.values", "--json"], proj, env)
        values = [e["value"] for e in json.loads(out)]
        assert u"texto unicode: ação" in values, values
        text, _ = run([sys.executable, "-m", "siren.values", "-n", "1"], proj, env)
        assert u"rodar.py:" in text, text

    @check("the MCP server answers an AI assistant (python -m siren.mcp)")
    def _():
        calls = [("siren_values", {"limit": 100}), ("siren_quality", {}), ("siren_snippets", {}), ("siren_env_missing", {})]
        stdin = u"".join(
            json.dumps({"jsonrpc": "2.0", "id": i, "method": "tools/call", "params": {"name": name, "arguments": args}}) + u"\n"
            for i, (name, args) in enumerate(calls))
        write(os.path.join(proj, ".env.example"), u"CHAVE=\n")
        out, _ = run([sys.executable, "-m", "siren.mcp", "--root", proj], proj, env, stdin=stdin.encode("utf-8"))
        results = [json.loads(l)["result"] for l in out.splitlines()]
        texts = [r["content"][0]["text"] for r in results]
        assert not any(r["isError"] for r in results), texts
        assert u"texto unicode: ação" in texts[0], texts[0]
        assert u"CHAVE" in texts[3], texts[3]

    @check("a child process (like Django runserver's autoreloader) has siren() too")
    def _():
        manage = os.path.join(proj, "manage.py")
        write(manage, u"""# -*- coding: utf-8 -*-
import subprocess, sys
if sys.argv[-1] == "child":
    siren(u"view: pedido aprovado")
else:
    sys.exit(subprocess.call([sys.executable, __file__, "runserver", "child"]))
""")
        run([sys.executable, manage, "runserver"], proj, env)
        values = [json.loads(l)["value"] for l in read(events).splitlines() if l.strip()]
        assert u"view: pedido aprovado" in values, values

    legacy = os.path.join(proj, "servico.py")

    @check("code quality on a Python 2 file (bridge)")
    def _():
        write(legacy, LEGACY_MODULE)
        result = bridge("quality", {"path": legacy, "threshold": 10}, proj, env)
        if sys.version_info[0] >= 3:
            # Python 2 syntax can't be parsed by Python 3: reported, not crashing.
            assert result["unparseable"], result
        else:
            assert result["files"] and not result["unparseable"], result

    @check("remove siren() calls from a Python 2 file")
    def _():
        write(legacy, LEGACY_MODULE)
        out, _ = run([sys.executable, "-m", "siren.clean", legacy], proj, env)
        cleaned = read(legacy)
        assert "siren" not in cleaned, cleaned
        assert "for s in servicos:\n        pass\n" in cleaned, cleaned
        assert u'print "total reajustado:", total' in cleaned, cleaned
        assert "3 linhas removidas" in out, out

    @check("dry run lists the file and count")
    def _():
        write(legacy, LEGACY_MODULE)
        out, _ = run([sys.executable, "-m", "siren.clean", legacy, "--dry-run"], proj, env)
        assert "(3 linhas)" in out, out
        assert "siren" in read(legacy)

    @check("snippets: save with accents, list, rename, remove (bridge)")
    def _():
        bridge("snippets_save", {"name": "consulta", "content": u"SELECT preço FROM {{tabela}}", "tags": ["sql"]}, proj, env)
        listed = bridge("snippets_list", {}, proj, env)
        assert [s["name"] for s in listed] == ["consulta"], listed
        assert u"preço" in listed[0]["content"], listed
        bridge("snippets_rename", {"old": "consulta", "new": "consulta2"}, proj, env)
        bridge("snippets_remove", {"name": "consulta2"}, proj, env)
        assert bridge("snippets_list", {}, proj, env) == []

    @check("HTTP requests: save, list, load, remove (bridge)")
    def _():
        bridge("http_save", {"name": "itens", "method": "POST", "url": "http://127.0.0.1:9/x", "json": {"preço": 1}}, proj, env)
        assert [r["name"] for r in bridge("http_list", {}, proj, env)] == ["itens"]
        assert bridge("http_load", {"name": "itens"}, proj, env)["method"] == "POST"
        assert bridge("http_remove", {"name": "itens"}, proj, env) is True

    @check("organize imports in a Python 2 file (bridge)")
    def _():
        source = (u"# -*- coding: utf-8 -*-\nimport django\nimport urllib2\nfrom loja import models\n"
                  u"import ConfigParser\n\nprint \"preço\"\n")
        os.makedirs(os.path.join(proj, "loja"))
        write(os.path.join(proj, "loja", "__init__.py"), u"")
        result = bridge("organize_imports", {"text": source, "path": os.path.join(proj, "x.py"), "workspace": proj}, proj, env)
        assert result["reason"] is None, result
        assert result["text"] == (u"# -*- coding: utf-8 -*-\nimport ConfigParser\nimport urllib2\n\nimport django\n\n"
                                  u"from loja import models\n\nprint \"preço\"\n"), result["text"]

    @check("organize imports: try/except import block and section headings (bridge)")
    def _():
        os.makedirs(os.path.join(proj, "apps"))
        write(os.path.join(proj, "apps", "__init__.py"), u"")
        source = (
            u"# -*- coding: utf-8 -*-\n"
            u"from django.db.models import Q\n"
            u"\n"
            u"from apps.admcore import models as adm_models\n"
            u"try:\n"
            u"    from django.utils.translation import ugettext as _\n"
            u"except:\n"
            u"    # django 4.2.x import\n"
            u"    from django.utils.translation import gettext as _\n"
            u"from datetime import date, datetime\n"
            u"from apps.financeiro.views.base import *\n"
            u"\n"
            u"import decimal\n"
            u"from apps.admcore import utils\n"
            u"import copy\n"
            u"\n"
            u"print \"preço\"\n"
        )
        headings = {"stdlib": u"Biblioteca padrão", "third_party": u"Terceiros", "first_party": u"Projeto"}
        args = {"text": source, "path": os.path.join(proj, "y.py"), "workspace": proj, "headings": headings}
        result = bridge("organize_imports", args, proj, env)
        assert result["reason"] is None, result
        expected = (
            u"# -*- coding: utf-8 -*-\n"
            u"# Biblioteca padrão\n"
            u"import copy\n"
            u"import decimal\n"
            u"from datetime import date, datetime\n"
            u"\n"
            u"# Terceiros\n"
            u"from django.db.models import Q\n"
            u"try:\n"
            u"    from django.utils.translation import ugettext as _\n"
            u"except:\n"
            u"    # django 4.2.x import\n"
            u"    from django.utils.translation import gettext as _\n"
            u"\n"
            u"# Projeto\n"
            u"from apps.admcore import models as adm_models\n"
            u"from apps.admcore import utils\n"
            u"from apps.financeiro.views.base import *\n"
            u"\n"
            u"print \"preço\"\n"
        )
        assert result["text"] == expected, result["text"]
        args["text"] = result["text"]
        assert bridge("organize_imports", args, proj, env)["changed"] is False

    @check("new file from template (bridge)")
    def _():
        created = bridge("scaffold", {"template": "class", "name": "Pedido", "path": proj}, proj, env)
        assert os.path.isfile(created[0]), created

    @check("Django class-based views from template (bridge)")
    def _():
        created = bridge("scaffold", {"template": "django-views", "name": "ItemPedido", "path": proj}, proj, env)
        assert created[0].endswith("item_pedido_views.py"), created
        source = read(created[0])
        compile(source.encode("utf-8"), created[0], "exec")
        assert "class ItemPedidoUpdateView(generic.UpdateView):" in source, source

    shutil.rmtree(work, ignore_errors=True)
    if failures:
        print("\n%d check(s) failed: %s" % (len(failures), ", ".join(failures)))
        sys.exit(1)
    print("\nall checks passed")


if __name__ == "__main__":
    main()
