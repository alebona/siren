# -*- coding: utf-8 -*-
"""
Show the values siren() captured: what the code actually did, for you or
for an AI assistant that can't see the editor.

    python -m siren.values              # the last 20 values
    python -m siren.values -n 50        # the last 50
    python -m siren.values --file views.py
    python -m siren.values --json       # for tools and AI agents
    python -m siren.values --clear      # forget them (e.g. before a run)
    python -m siren.values --show-secrets  # don't hide passwords and tokens

The values come from the file the VS Code extension names in
SIREN_VSCODE_EVENTS (set in its terminals and, after "Enable for This
Python Environment", for every program of that Python).
"""
from __future__ import print_function

import io
import json
import os
import sys

from ._output import safe_print
from .core import EDITOR_EVENTS_ENV
from .redact import redact_event

try:
    text_type = unicode  # noqa: F821 (Python 2)
except NameError:
    text_type = str


def events_path():
    return os.environ.get(EDITOR_EVENTS_ENV)


def read_events(path):
    events = []
    with io.open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                events.append(json.loads(line))
            except ValueError:
                continue  # a line still being written
    return events


def _relative(path):
    try:
        rel = os.path.relpath(path)
    except ValueError:  # another drive on Windows
        return path
    return path if rel.startswith("..") else rel


def format_event(event):
    label = u" [%s]" % event["label"] if event.get("label") else u""
    return u"%s:%s%s  %s = %s" % (_relative(event["file"]), event["line"], label, event["name"], event["value"])


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    as_json = "--json" in args
    clear = "--clear" in args
    count = 20
    only_file = None
    if "-n" in args:
        count = int(args[args.index("-n") + 1])
    if "--file" in args:
        only_file = args[args.index("--file") + 1]

    path = events_path()
    if not path:
        safe_print(
            u"No Siren values here: %s isn't set. Run this in a VS Code terminal, or run "
            u"\"Siren: Enable for This Python Environment\" so every program gets it." % EDITOR_EVENTS_ENV
        )
        return 1
    if clear:
        io.open(path, "w").close()
        safe_print(u"Siren values cleared.")
        return 0
    events = read_events(path) if os.path.exists(path) else []
    if only_file:
        wanted = os.path.normcase(os.path.abspath(only_file))
        events = [
            e for e in events
            if os.path.normcase(e["file"]) == wanted or os.path.normcase(e["file"]).endswith(os.path.normcase(only_file))
        ]
    events = events[-count:] if count > 0 else events
    if "--show-secrets" not in args:
        events = [redact_event(e) for e in events]
    if as_json:
        safe_print(json.dumps(events, ensure_ascii=False))
    elif not events:
        safe_print(u"No values captured yet. Add siren(x) to the code and run it.")
    else:
        for event in events:
            safe_print(format_event(event))
    return 0


if __name__ == "__main__":
    sys.exit(main())
