# -*- coding: utf-8 -*-
"""
Lightweight, local code-quality helpers built on the stdlib `ast` module.
No external dependencies (no pyflakes/radon/etc).

Usage:
    siren-quality deadcode [path]
    siren-quality lint [path]
    siren-quality complexity [path]
"""
from __future__ import print_function

import argparse
import ast
import io
import os
import re
import sys
import tokenize

from ._cli import banner
from ._output import safe_print
from .core import find_project_root

try:
    text_type = unicode  # Python 2
except NameError:
    text_type = str  # Python 3

IGNORE_DIRS = {
    "venv",
    ".venv",
    "__pycache__",
    "doc",
    "docs",
    ".git",
    "node_modules",
}

_DEF_TYPES = tuple(
    t for t in (
        getattr(ast, "FunctionDef", None),
        getattr(ast, "AsyncFunctionDef", None),
        getattr(ast, "ClassDef", None),
    ) if t is not None
)

_FUNC_TYPES = tuple(
    t for t in (
        getattr(ast, "FunctionDef", None),
        getattr(ast, "AsyncFunctionDef", None),
    ) if t is not None
)


def _iter_py_files(root):
    if os.path.isfile(root):
        if root.endswith(".py"):
            yield root
        return

    for base, dirs, files in os.walk(root):
        dirs[:] = [
            d for d in dirs
            if d.lower() not in IGNORE_DIRS and not os.path.exists(os.path.join(base, d, "pyvenv.cfg"))
        ]
        for name in files:
            if name.endswith(".py"):
                yield os.path.join(base, name)


def _read(path):
    with io.open(path, "r", encoding="utf-8") as f:
        return f.read()


def _parse(source, filename):
    """
    ast.parse()/compile() on Python 2 raises `SyntaxError: encoding
    declaration in Unicode string` when given an already-decoded unicode
    string that still contains a `# -*- coding: ... -*-` line - which
    every file in this project (and most real Python 2 codebases) has.
    Encoding back to bytes first sidesteps this: the parser detects the
    encoding itself from the declaration, exactly like it would reading
    the file directly, and Python 3's ast.parse() accepts bytes the same
    way so this is a no-op behavior change there.
    """
    if isinstance(source, text_type):
        source = source.encode("utf-8")
    return ast.parse(source, filename=filename)


# ---------------------------------------------------------------------------
# deadcode
# ---------------------------------------------------------------------------

DJANGO_BASES = ("Model", "Migration", "AppConfig", "BaseCommand")

# Files looked at to find where a name is used. In a folder bigger than this
# nobody can tell in a reasonable time, so nothing is said.
MAX_FILES = 5000


def _last_name(node):
    """`Model` for both Model and models.Model."""
    return getattr(node, "attr", None) or getattr(node, "id", None)


def _names_used(source, names):
    """Which of `names` this source uses: in code, or in a dotted path such as "app.views.home"."""
    found = set(re.findall(r"\b(?:%s)\b" % "|".join(re.escape(n) for n in names), source))
    if not found:
        return found
    try:
        tree = _parse(source, "<string>")
    except (SyntaxError, ValueError):
        return found
    used = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Name, ast.Attribute)):
            used.add(_last_name(node))
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            used.update(alias.name.split(".")[-1] for alias in node.names)
        else:
            text = getattr(node, "s", None) if type(node).__name__ == "Str" else getattr(node, "value", None)
            if isinstance(text, (str, text_type)):
                used.add(text.split(".")[-1])
    return found & used


def used_elsewhere(candidates, path):
    """
    `candidates` maps each file to names it defines and doesn't use. Returns
    the (file, name) pairs that another file of the project uses. `path` is
    what is being checked: the search covers the whole project around it.
    """
    pending = {}
    for filepath, names in candidates.items():
        for name in names:
            pending.setdefault(name, set()).add(os.path.abspath(filepath))
    used = set()
    if not pending:
        return used
    start = os.path.abspath(path)
    if os.path.isfile(start):
        start = os.path.dirname(start)
    for count, other in enumerate(_iter_py_files(find_project_root(start) or start)):
        if not pending:
            break
        if count >= MAX_FILES:
            return used | {(f, name) for name, files in pending.items() for f in files}
        try:
            found = _names_used(_read(other), pending)
        except (IOError, OSError, UnicodeDecodeError):
            continue
        for name in found:
            files = pending.pop(name)
            own = files & {os.path.abspath(other)}  # its own file was already looked at
            used.update((f, name) for f in files - own)
            if own:
                pending[name] = own
    return used


def find_dead_code(source, filename="<string>"):
    """
    Heuristic: unused imports, and module-level functions/classes never
    referenced by name anywhere else in the same file. This can't see
    cross-file usage (e.g. something imported elsewhere from this module):
    pass the "unused defs" to used_elsewhere() to look for it.
    """
    tree = _parse(source, filename)

    imported = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                name = alias.asname or alias.name.split(".")[0]
                imported[name] = node.lineno
        elif isinstance(node, ast.ImportFrom):
            if node.module == "__future__":
                continue  # compiler directives, never referenced by name
            for alias in node.names:
                if alias.name == "*":
                    continue
                name = alias.asname or alias.name
                imported[name] = node.lineno

    used_names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Name):
            used_names.add(node.id)

    unused_imports = sorted(
        ((name, lineno) for name, lineno in imported.items() if name not in used_names),
        key=lambda t: t[1],
    )

    defined = {}
    # A module that reads globals() (or vars()) may call any of its functions
    # by name (dispatch tables, plugin registries): "unused" can't be told.
    dynamic = "globals" in used_names or "vars" in used_names
    for node in tree.body if not dynamic else []:
        if not isinstance(node, _DEF_TYPES):
            continue
        # Found by name or registered elsewhere, not called in this file:
        # test functions/classes (unittest, pytest) and decorated defs
        # (@app.route, @pytest.fixture, @receiver, ...).
        if node.name.lower().startswith("test") or getattr(node, "decorator_list", None):
            continue
        # Django finds these by itself, without any code naming them.
        if any(_last_name(base) in DJANGO_BASES for base in getattr(node, "bases", [])):
            continue
        defined[node.name] = node.lineno

    unused_defs = sorted(
        (
            (name, lineno) for name, lineno in defined.items()
            if name not in used_names and not name.startswith("_")
        ),
        key=lambda t: t[1],
    )

    return {"unused_imports": unused_imports, "unused_defs": unused_defs}


# ---------------------------------------------------------------------------
# lint
# ---------------------------------------------------------------------------

def find_lint_issues(source, filename="<string>"):
    issues = []

    try:
        for tok in tokenize.generate_tokens(io.StringIO(source).readline):
            if tok[0] == tokenize.COMMENT:
                text = tok[1]
                upper = text.upper()
                if "TODO" in upper or "FIXME" in upper:
                    issues.append(("todo", tok[2][0], text.strip()))
    except tokenize.TokenError:
        pass

    tree = _parse(source, filename)

    for node in ast.walk(tree):
        if isinstance(node, ast.ExceptHandler) and node.type is None:
            issues.append(("bare-except", node.lineno, "bare 'except:' clause"))
        elif isinstance(node, ast.Call):
            func = node.func
            if isinstance(func, ast.Attribute) and func.attr == "set_trace" \
                    and isinstance(func.value, ast.Name) and func.value.id == "pdb":
                issues.append(("debugger", node.lineno, "pdb.set_trace() left in code"))
            elif isinstance(func, ast.Name) and func.id == "breakpoint":
                issues.append(("debugger", node.lineno, "breakpoint() left in code"))

    return sorted(issues, key=lambda t: t[1])


# ---------------------------------------------------------------------------
# complexity
# ---------------------------------------------------------------------------

_DECISION_NODES = tuple(
    t for t in (
        ast.If,
        ast.For,
        getattr(ast, "AsyncFor", None),
        ast.While,
        ast.ExceptHandler,
        ast.Assert,
        getattr(ast, "IfExp", None),
    ) if t is not None
)


def _complexity_of(func_node):
    complexity = 1
    for node in ast.walk(func_node):
        if isinstance(node, _DECISION_NODES):
            complexity += 1
        elif isinstance(node, ast.BoolOp):
            complexity += len(node.values) - 1
        elif isinstance(node, ast.comprehension):
            complexity += 1 + len(node.ifs)
    return complexity


def find_complexity(source, filename="<string>"):
    tree = _parse(source, filename)
    results = []
    for node in ast.walk(tree):
        if isinstance(node, _FUNC_TYPES):
            results.append((node.name, node.lineno, _complexity_of(node)))
    return sorted(results, key=lambda t: t[2], reverse=True)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def _report_unparseable(failed_files):
    for filepath, error in failed_files:
        safe_print(banner("QUALITY", "{}: could not parse ({})".format(filepath, error)))


def _run_deadcode(path):
    found_anything = False
    failed_files = []
    results = []
    for filepath in _iter_py_files(path):
        try:
            results.append((filepath, find_dead_code(_read(filepath), filepath)))
        except SyntaxError as e:
            failed_files.append((filepath, e))
    used = used_elsewhere({f: [name for name, _ in r["unused_defs"]] for f, r in results}, path)

    for filepath, result in results:
        for name, lineno in result["unused_imports"]:
            found_anything = True
            safe_print(banner("QUALITY", "{}:{} unused import '{}'".format(filepath, lineno, name)))
        for name, lineno in result["unused_defs"]:
            if (os.path.abspath(filepath), name) in used:
                continue
            found_anything = True
            safe_print(banner("QUALITY", "{}:{} '{}' isn't used in this project (candidate: something may call it by name)".format(filepath, lineno, name)))

    _report_unparseable(failed_files)

    if not found_anything and not failed_files:
        safe_print(banner("QUALITY", "no dead code candidates found"))
    elif not found_anything:
        safe_print(banner("QUALITY", "no dead code candidates found in the files that could be parsed"))

    return 1 if (found_anything or failed_files) else 0


def _run_lint(path):
    found_anything = False
    failed_files = []
    for filepath in _iter_py_files(path):
        try:
            issues = find_lint_issues(_read(filepath), filepath)
        except SyntaxError as e:
            failed_files.append((filepath, e))
            continue

        for kind, lineno, message in issues:
            found_anything = True
            safe_print(banner("QUALITY", "{}:{} [{}] {}".format(filepath, lineno, kind, message)))

    _report_unparseable(failed_files)

    if not found_anything and not failed_files:
        safe_print(banner("QUALITY", "no lint issues found"))
    elif not found_anything:
        safe_print(banner("QUALITY", "no lint issues found in the files that could be parsed"))

    return 1 if (found_anything or failed_files) else 0


def _run_complexity(path, threshold=10):
    found_high = False
    failed_files = []
    for filepath in _iter_py_files(path):
        try:
            results = find_complexity(_read(filepath), filepath)
        except SyntaxError as e:
            failed_files.append((filepath, e))
            continue

        for name, lineno, complexity in results:
            flag = " [HIGH]" if complexity > threshold else ""
            if complexity > threshold:
                found_high = True
            safe_print(banner("QUALITY", "{}:{} {}() complexity={}{}".format(filepath, lineno, name, complexity, flag)))

    _report_unparseable(failed_files)

    return 1 if (found_high or failed_files) else 0


def main():
    parser = argparse.ArgumentParser(prog="siren-quality")
    subparsers = parser.add_subparsers(dest="command")

    deadcode_parser = subparsers.add_parser("deadcode")
    deadcode_parser.add_argument("path", nargs="?", default=".")

    lint_parser = subparsers.add_parser("lint")
    lint_parser.add_argument("path", nargs="?", default=".")

    complexity_parser = subparsers.add_parser("complexity")
    complexity_parser.add_argument("path", nargs="?", default=".")
    complexity_parser.add_argument("--threshold", type=int, default=10)

    args = parser.parse_args()

    if args.command == "deadcode":
        sys.exit(_run_deadcode(args.path))
    elif args.command == "lint":
        sys.exit(_run_lint(args.path))
    elif args.command == "complexity":
        sys.exit(_run_complexity(args.path, args.threshold))
    else:
        parser.print_help()
        sys.exit(1)


if __name__ == "__main__":
    main()
