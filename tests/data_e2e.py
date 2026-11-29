# -*- coding: utf-8 -*-
"""
End-to-end check for data work: real pandas and numpy, run as a notebook
cell through IPython (the engine of Jupyter kernels, VS Code's included),
in a process that has Siren the way a kernel does after "Enable for This
Python Environment": siren() with no import, a readable one-line summary
for tables and arrays, the variable's name found in the cell's source.

    pip install pandas numpy ipython
    python tests/data_e2e.py
"""
from __future__ import print_function

import io
import json
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUNTIME = os.path.join(ROOT, "vscode", "python")

CELL = u"""import pandas as pd
import numpy as np
vendas = pd.DataFrame({"produto": ["café", "pão", "leite"], "preco": [7.5, 1.25, 4.0]})
siren(vendas)
siren(vendas["preco"])
matriz = np.arange(12).reshape(3, 4)
siren(matriz)
total = siren(vendas["preco"].sum())
"""

KERNEL = u"""
from IPython.core.interactiveshell import InteractiveShell
import json, sys
shell = InteractiveShell.instance()
result = shell.run_cell(json.loads(sys.argv[1]))
sys.exit(0 if result.success else 1)
"""


def main():
    events = tempfile.mktemp(suffix=".jsonl")
    env = dict(os.environ)
    env.update({
        "PYTHONPATH": os.pathsep.join([ROOT, RUNTIME]),
        "SIREN_VSCODE_EVENTS": events,
        "PYTHONIOENCODING": "utf-8",
    })
    proc = subprocess.Popen([sys.executable, "-c", KERNEL, json.dumps(CELL)], env=env,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    out = proc.communicate()[0].decode("utf-8", "replace")
    assert proc.returncode == 0, "the cell failed:\n" + out
    with io.open(events, encoding="utf-8") as f:
        captured = [json.loads(line) for line in f if line.strip()]
    os.remove(events)
    by_name = dict((e["name"], e) for e in captured)

    checks = [
        ("vendas", u"DataFrame 3 rows × 2 columns: produto, preco"),
        ('vendas["preco"]', u"Series 'preco' 3 values (float64)"),
    ]
    failures = []
    for name, summary in checks:
        event = by_name.get(name)
        if not event or event.get("summary") != summary:
            failures.append("%s: expected summary %r, got %r" % (name, summary, event))
    matriz = by_name.get("matriz")
    if not matriz or not matriz.get("summary", "").startswith("ndarray shape (3, 4) int"):
        failures.append("matriz: %r" % matriz)
    if u"café" not in by_name.get("vendas", {}).get("value", ""):
        failures.append("the DataFrame preview is missing its rows: %r" % by_name.get("vendas"))
    total = by_name.get('vendas["preco"].sum()')
    if not total or total["value"] != "12.75":
        failures.append("a numpy scalar should print as its value: %r" % total)
    if u"DataFrame 3 rows" not in out:
        failures.append("the cell output doesn't show the summary:\n" + out)

    print("Python %s" % sys.version.split()[0])
    if failures:
        print("FAIL\n  " + "\n  ".join(failures))
        sys.exit(1)
    print("  ok   pandas DataFrame and Series, numpy array, in an IPython cell")


if __name__ == "__main__":
    main()
