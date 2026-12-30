# -*- coding: utf-8 -*-
"""
Local MCP server: lets an AI assistant read what Siren knows about a
project, and nothing else. "Set Up for AI Assistants" in VS Code writes the
configuration that starts it; the assistant runs it as a child process and
talks to it through stdin/stdout, so there is no port, account or network.

    python -m siren.mcp --root /path/to/project

Everything here only reads. Secrets are hidden (see redact.py) and of .env
files only key names are used, never values.
"""
from __future__ import print_function

import json
import os
import sys

from . import envtool, snippets
from ._bridge import op_quality
from .projects import choose_events
from .redact import redact_event, redact_text
from .values import events_path, format_event, read_events

PROTOCOL_VERSIONS = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")
MAX_ITEMS = 100
MAX_VALUE = 1000  # characters of one value
MAX_TEXT = 20000  # characters of one answer
ENV_EXAMPLES = (".env.example", ".env.sample", ".env.template")

try:
    text_type = unicode  # noqa: F821 (Python 2)
except NameError:
    text_type = str


class ToolError(Exception):
    """A problem the assistant should read, not a bug."""


def _inside(root, path):
    """`path` as an absolute path, refusing anything outside the project."""
    root = os.path.realpath(root)
    full = os.path.realpath(os.path.join(root, path))
    if full != root and not full.startswith(root.rstrip(os.sep) + os.sep):
        raise ToolError(u"Siren only reads files inside the project.")
    if not os.path.exists(full):
        raise ToolError(u"Not found in the project: %s" % path)
    return full


def _limit(args):
    try:
        return max(1, min(int(args.get("limit", 20)), MAX_ITEMS))
    except (TypeError, ValueError):
        raise ToolError(u"limit must be a number")


def read_values(root, args):
    path = events_path()
    if not path:
        raise ToolError(u"Siren isn't enabled for this Python. In VS Code, run \"Siren: Set Up for AI Assistants\".")
    events = read_events(path) if os.path.exists(path) else []
    if args.get("file"):
        # Whole path parts, so "views.py" doesn't match "old_views.py".
        wanted = os.path.normcase(os.path.normpath(args["file"]))
        events = [e for e in events
                  if (os.sep + os.path.normcase(e["file"])).endswith(os.sep + wanted.lstrip(os.sep))]
    if not events:
        return u"No values captured. Add siren(x) to the code, run it, and read again."
    lines = []
    for event in events[-_limit(args):]:
        event = redact_event(dict(event, value=event["value"][:MAX_TEXT]))
        if len(event["value"]) > MAX_VALUE:
            event["value"] = event["value"][:MAX_VALUE] + u"... (cut)"
        lines.append(format_event(event))
    # The newest values matter most: drop the oldest when there are too many.
    size = 0
    kept = []
    for line in reversed(lines):
        size += len(line) + 1
        if size > MAX_TEXT:
            kept.append(u"(older values left out; use file or limit)")
            break
        kept.append(line)
    return u"\n".join(reversed(kept))


def check_quality(root, args):
    result = op_quality({"path": _inside(root, args.get("path") or ".")})
    base = os.path.realpath(root)
    lines = [
        u"%s:%s  %s" % (os.path.relpath(f["file"], base), issue["line"], redact_text(_text(issue["message"]), code=True))
        for f in result["files"] for issue in f["issues"]
    ]
    lines += [u"%s  can't be read as Python: %s" % (os.path.relpath(f["file"], base), redact_text(_text(f["error"]), code=True))
              for f in result["unparseable"]]
    limit = _limit(args)
    if len(lines) > limit:
        lines = lines[:limit] + [u"(%d more; raise limit or pass a narrower path)" % (len(lines) - limit)]
    return u"\n".join(lines) or u"No problems found."


def read_snippets(root, args):
    if args.get("name"):
        if args["name"] not in snippets.list_snippets():
            raise ToolError(u"No snippet with that name.")
        return redact_text(_text(snippets.show(args["name"]) or u""), code=True)
    names = snippets.search(args["search"]) if args.get("search") else snippets.list_snippets()
    if not names:
        return u"No snippets found."
    limit = _limit(args)
    lines = []
    for name in names[:limit]:
        tags = snippets.metadata(name).get("tags", [])
        lines.append(_text(name) + (u" [%s]" % u", ".join(tags) if tags else u""))
    if len(names) > limit:
        lines.append(u"(%d more; use search)" % (len(names) - limit))
    return u"\n".join(lines)


def missing_env_keys(root, args):
    example = next((n for n in ENV_EXAMPLES if os.path.isfile(os.path.join(root, n))), None)
    if not example:
        raise ToolError(u"This project has no .env.example to compare with.")
    example_path = os.path.join(root, example)
    env_path = os.path.join(root, ".env")
    if not os.path.exists(env_path):
        missing = sorted(envtool.diff(example_path, example_path)["example_keys"] or [])
        return u"There is no .env file. Keys in %s: %s" % (example, u", ".join(missing) or u"none")
    result = envtool.diff(example_path, env_path)
    if result["example_keys"] is None or result["env_keys"] is None:
        raise ToolError(u"Couldn't read .env or %s." % example)
    # Only names written in the example are answered. Reading names from .env
    # itself could take a line of a multi-line value for a name.
    if not result["missing_in_env"]:
        return u"No keys missing: .env has every key of %s." % example
    return u"In %s but missing from .env: %s" % (example, u", ".join(result["missing_in_env"]))


def _tool(description, handler, **properties):
    return {
        "description": description,
        "handler": handler,
        "inputSchema": {"type": "object", "properties": properties},
    }


_LIMIT = {"type": "integer", "minimum": 1, "maximum": MAX_ITEMS, "description": "How many to return (default 20)"}

TOOLS = {
    "siren_values": _tool(
        "Values captured by siren(x) calls when the project's Python code ran, oldest first, as file:line name = value. "
        "Add siren(x) to the code, run it, then call this to see what the code actually did. Secrets are hidden.",
        read_values,
        file={"type": "string", "description": "Only this file, e.g. views.py or app/views.py"},
        limit=_LIMIT),
    "siren_quality": _tool(
        "Problems in the project's Python code: unused imports and functions, bare except, leftover breakpoints, TODOs, complex functions.",
        check_quality,
        path={"type": "string", "description": "File or folder inside the project (default: all of it)"},
        limit=_LIMIT),
    "siren_snippets": _tool(
        "Code snippets the user saved in Siren for reuse. Without name, lists them; with name, returns the code.",
        read_snippets,
        name={"type": "string", "description": "Snippet to read"},
        search={"type": "string", "description": "Only list snippets with this text in the name, tags or code"},
        limit=_LIMIT),
    "siren_env_missing": _tool(
        "Names of the keys in .env.example that .env doesn't have. Never returns values.",
        missing_env_keys),
}


def _text(value):
    return value if isinstance(value, text_type) else value.decode("utf-8", "replace")


def call_tool(root, name, args):
    try:
        text, failed = TOOLS[name]["handler"](root, args), False
    except ToolError as e:
        text, failed = e.args[0], True
    except Exception as e:  # its message could quote what was being read
        text, failed = u"Siren couldn't do this (%s)." % type(e).__name__, True
    if len(text) > MAX_TEXT:
        text = text[:MAX_TEXT] + u"\n(cut)"
    return {"content": [{"type": "text", "text": text}], "isError": failed}


def handle(root, request):
    """The response to one JSON-RPC message, or None for a notification."""
    if not isinstance(request, dict) or "method" not in request:
        # A response to a request we never send, or not JSON-RPC at all.
        return None if isinstance(request, dict) and "id" in request else _error(None, -32600, "Invalid request")
    if "id" not in request:
        return None
    method = request["method"]
    params = request.get("params") or {}
    if method == "initialize":
        asked = params.get("protocolVersion")
        result = {
            "protocolVersion": asked if asked in PROTOCOL_VERSIONS else PROTOCOL_VERSIONS[0],
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "siren", "version": "1"},
        }
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {"tools": [
            {"name": name, "description": t["description"], "inputSchema": t["inputSchema"],
             "annotations": {"readOnlyHint": True, "openWorldHint": False}}
            for name, t in sorted(TOOLS.items())
        ]}
    elif method == "tools/call":
        if params.get("name") not in TOOLS:
            return _error(request["id"], -32602, "Unknown tool")
        result = call_tool(root, params["name"], params.get("arguments") or {})
    else:
        return _error(request["id"], -32601, "Method not found")
    return {"jsonrpc": "2.0", "id": request["id"], "result": result}


def _error(request_id, code, message):
    return {"jsonrpc": "2.0", "id": request_id, "error": {"code": code, "message": message}}


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    root = os.path.abspath(args[args.index("--root") + 1] if "--root" in args else os.curdir)
    choose_events([root])  # this project's values, whatever started this
    os.chdir(root)  # assistants start this from anywhere; paths are shown from the project
    stdin = getattr(sys.stdin, "buffer", sys.stdin)
    stdout = getattr(sys.stdout, "buffer", sys.stdout)
    sys.stdout = sys.stderr  # stdout carries only the protocol
    while True:
        line = stdin.readline()
        if not line:
            return 0
        if not line.strip():
            continue
        try:
            response = handle(root, json.loads(line.decode("utf-8")))
        except ValueError:
            response = _error(None, -32700, "Parse error")
        if response is not None:
            stdout.write(json.dumps(response, ensure_ascii=True).encode("ascii") + b"\n")
            stdout.flush()


if __name__ == "__main__":
    sys.exit(main())
