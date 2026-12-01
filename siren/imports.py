# -*- coding: utf-8 -*-
"""
Organize a module's imports the way PEP 8 asks, in the layout isort and
Black produce, on Python 2.7 and 3 (it reads code with tokenize, so Python 2
syntax elsewhere in the file is fine):

    from __future__ import ...      # future
                                    # (blank line between groups)
    import os                       # standard library
    from datetime import datetime

    from django.db import models    # third party

    from myapp.utils import fmt     # this project

    from .forms import OrderForm    # relative

Within a group, `import x` lines come first, then `from x import ...`, each
sorted alphabetically; names are ordered CONSTANTS, Classes, functions.
`import a, b` is split; `from x import a` and `from x import b` are merged;
long lines are wrapped in parentheses.

Only the first block of top-level imports is touched: imports inside
functions or under try/except stay where they are, and nothing is removed.
When the block has something this can't rewrite safely (a comment inside
parentheses, `;`, an `isort: skip`), the file is left as it is and the
reason is returned.
"""
from __future__ import print_function

import io
import os
import sys
import tokenize

from ._stdlib import STDLIB

try:
    text_type = unicode  # noqa: F821 (Python 2)
except NameError:
    text_type = str

FUTURE, STDLIB_SECTION, THIRD_PARTY, FIRST_PARTY, RELATIVE = range(5)
_SKIP = (tokenize.NL, tokenize.COMMENT, tokenize.INDENT, tokenize.DEDENT)


class Skip(Exception):
    """The import block has something this can't rewrite safely."""


class _Import(object):
    def __init__(self, kind, module, names, comments_above, trailing):
        self.kind = kind                      # "import" or "from"
        self.module = module                  # "os.path", "..models"
        self.names = names                    # [(name, alias or None)]
        self.comments_above = comments_above  # whole comment lines, as written
        self.trailing = trailing              # "# comment" after the statement, or None


def _stdlib():
    names = set(STDLIB)
    names.update(getattr(sys, "stdlib_module_names", ()))
    names.update(sys.builtin_module_names)
    return names


def _local_names(roots):
    """Top-level modules and packages that live in the project."""
    names = set()
    for root in roots:
        try:
            entries = os.listdir(root)
        except OSError:
            continue
        for entry in entries:
            full = os.path.join(root, entry)
            if entry.endswith(".py"):
                names.add(entry[:-3])
            elif os.path.isdir(full) and not entry.startswith(".") and (
                os.path.exists(os.path.join(full, "__init__.py")) or entry not in ("venv", "env", "node_modules")
            ):
                names.add(entry)
    return names


def source_roots(path, workspace=None):
    """
    Folders whose top-level modules count as "this project": the workspace,
    the folder holding the outermost package that contains `path`, and the
    nearest folder with a manage.py (Django keeps its apps there).
    """
    roots = []
    if workspace:
        roots.append(workspace)
    if path:
        folder = os.path.dirname(os.path.abspath(path))
        while os.path.exists(os.path.join(folder, "__init__.py")):
            parent = os.path.dirname(folder)
            if parent == folder:
                break
            folder = parent
        roots.append(folder)
        probe = os.path.dirname(os.path.abspath(path))
        while True:
            if os.path.exists(os.path.join(probe, "manage.py")):
                roots.append(probe)
                break
            parent = os.path.dirname(probe)
            if parent == probe or (workspace and not probe.startswith(workspace)):
                break
            probe = parent
    return roots


def _section(module, stdlib, local):
    if module == "__future__":
        return FUTURE
    if module.startswith("."):
        return RELATIVE
    top = module.split(".")[0]
    if top in stdlib:
        return STDLIB_SECTION
    if top in local:
        return FIRST_PARTY
    return THIRD_PARTY


def _name_key(item):
    name = item[0]
    if len(name) > 1 and name.isupper():
        kind = 0  # CONSTANT
    elif name[:1].isupper():
        kind = 1  # Class
    else:
        kind = 2  # function or module
    return (kind, name.lower(), name)


def _module_key(module):
    return (module.lstrip(".").lower(), -len(module) + len(module.lstrip(".")), module)


def _statements(tokens):
    """Group tokens into logical lines: (first_row, last_row, tokens)."""
    current = []
    for tok in tokens:
        if tok[0] == tokenize.ENDMARKER:
            break
        if not current and tok[0] in _SKIP:
            continue
        current.append(tok)
        if tok[0] == tokenize.NEWLINE:
            yield current[0][2][0], tok[2][0], current
            current = []


def _parse(stmt_tokens, comments_above):
    """One import statement -> list of _Import (`import a, b` gives two)."""
    toks = [t for t in stmt_tokens if t[0] not in (tokenize.NL, tokenize.NEWLINE)]
    trailing = None
    if toks and toks[-1][0] == tokenize.COMMENT:
        trailing = toks.pop()[1].strip()
    if any(t[0] == tokenize.COMMENT for t in toks):
        raise Skip("a comment inside an import")
    if any(t[1] == ";" for t in toks):
        raise Skip("several statements on one line (;)")
    words = [t[1] for t in toks]

    def names_from(parts):
        out = []
        item = []
        for word in parts + [","]:
            if word in ("(", ")"):
                continue
            if word == ",":
                if item:
                    if len(item) == 1:
                        out.append((item[0], None))
                    elif len(item) == 3 and item[1] == "as":
                        out.append((item[0], item[2]))
                    else:
                        raise Skip("an import this can't read: %s" % " ".join(words))
                item = []
            else:
                item.append(word)
        return out

    if words[0] == "import":
        dotted = []
        merged = []
        for word in words[1:] + [","]:
            if word == ",":
                merged.append(" ".join(dotted))
                dotted = []
            else:
                dotted.append(word)
        result = []
        for part in merged:
            pieces = part.replace(" . ", ".").replace(" .", ".").replace(". ", ".").split(" ")
            if len(pieces) == 1:
                result.append(_Import("import", pieces[0], [(pieces[0], None)], [], None))
            elif len(pieces) == 3 and pieces[1] == "as":
                result.append(_Import("import", pieces[0], [(pieces[0], pieces[2])], [], None))
            else:
                raise Skip("an import this can't read: %s" % " ".join(words))
        result[0].comments_above = comments_above
        result[-1].trailing = trailing
        return result

    # from <module> import <names>
    index = words.index("import")
    module = "".join(words[1:index])
    return [_Import("from", module, names_from(words[index + 1:]), comments_above, trailing)]


def _render(imp, line_length):
    lines = list(imp.comments_above)
    if imp.kind == "import":
        name, alias = imp.names[0]
        text = "import %s" % name + (" as %s" % alias if alias else "")
        lines.append(text + ("  " + imp.trailing if imp.trailing else ""))
        return lines
    parts = [n + (" as %s" % a if a else "") for n, a in imp.names]
    one_line = "from %s import %s" % (imp.module, ", ".join(parts))
    with_comment = one_line + ("  " + imp.trailing if imp.trailing else "")
    if len(with_comment) <= line_length or parts == ["*"]:
        lines.append(with_comment)
        return lines
    lines.append("from %s import (" % imp.module + ("  " + imp.trailing if imp.trailing else ""))
    lines.extend("    %s," % part for part in parts)
    lines.append(")")
    return lines


def _is_dunder_assignment(stmt_tokens):
    """`__name__ = <value>` at the top level, e.g. __author__ or __version__."""
    toks = [t for t in stmt_tokens if t[0] not in _SKIP + (tokenize.NEWLINE, tokenize.COMMENT)]
    return (
        len(toks) >= 3
        and toks[0][0] == tokenize.NAME
        and toks[0][2][1] == 0
        and toks[0][1].startswith("__")
        and toks[0][1].endswith("__")
        and toks[1][1] == "="
    )


def organize(source, roots=(), line_length=79):
    """
    Return (new_source, reason). new_source is `source` unchanged when the
    imports are already in order, or when reason (a short sentence) says
    why the file was left alone.
    """
    newline = "\r\n" if "\r\n" in source else "\n"
    lines = source.splitlines(True)
    try:
        tokens = list(tokenize.generate_tokens(io.StringIO(source).readline))
    except (tokenize.TokenError, IndentationError, SyntaxError) as e:
        return source, "the file can't be read as Python (%s)" % e
    statements = list(_statements(tokens))
    comment_rows = set(t[2][0] for t in tokens if t[0] == tokenize.COMMENT)

    def is_import(stmt):
        first = stmt[2][0]
        return first[0] == tokenize.NAME and first[1] in ("import", "from") and first[2][1] == 0

    # Skip a module docstring, then find the first top-level import.
    index = 0
    if statements and statements[0][2][0][0] == tokenize.STRING and len(
        [t for t in statements[0][2] if t[0] not in _SKIP + (tokenize.NEWLINE,)]
    ) == 1:
        index = 1
    # Module dunders (__author__ = ..., __version__ = ...) may sit between the
    # docstring and the imports, as PEP 8 shows; they stay where they are.
    while index < len(statements) and _is_dunder_assignment(statements[index][2]):
        index += 1
    if index >= len(statements) or not is_import(statements[index]):
        later = [s for s in statements[index:] if is_import(s)]
        if not later:
            return source, None  # no imports at all: nothing to do
        return source, (
            "the imports don't start the file: line %d comes before the first one, at line %d. "
            "PEP 8 puts imports right after the module docstring" % (statements[index][0], later[0][0])
        )
    block = []
    while index < len(statements) and is_import(statements[index]):
        block.append(statements[index])
        index += 1

    text_of = lambda row: lines[row - 1].rstrip("\r\n")
    if any("isort:skip" in text_of(r).replace(" ", "") or "isort:off" in text_of(r).replace(" ", "")
           for first, last, _ in block for r in range(first, last + 1)):
        return source, "an isort: skip / isort: off marker"

    # Comment lines between imports belong to the import below them and move
    # with it; the ones above the first import stay where they are.
    imports = []
    try:
        previous_end = block[0][0] - 1
        for first, last, stmt_tokens in block:
            above = [text_of(r) for r in range(previous_end + 1, first) if r in comment_rows]
            imports.extend(_parse(stmt_tokens, above))
            previous_end = last
    except Skip as e:
        return source, str(e)
    block_first = block[0][0]
    block_last = block[-1][1]

    stdlib = _stdlib()
    local = _local_names(roots)
    sections = {}
    for imp in imports:
        sections.setdefault(_section(imp.module, stdlib, local), []).append(imp)

    rendered = []
    for section in sorted(sections):
        items = _merge(sections[section])
        plain = sorted((i for i in items if i.kind == "import"), key=lambda i: _module_key(i.module))
        froms = sorted((i for i in items if i.kind == "from"), key=lambda i: _module_key(i.module))
        group = []
        for imp in plain + froms:
            group.extend(_render(imp, line_length))
        rendered.append(group)

    out_lines = []
    for i, group in enumerate(rendered):
        if i:
            out_lines.append("")
        out_lines.extend(group)
    new_block = newline.join(out_lines) + newline
    ending = lines[block_last - 1][len(lines[block_last - 1].rstrip("\r\n")):]
    if not ending:
        new_block = new_block[: -len(newline)]  # the block ended the file without a newline
    new_source = "".join(lines[: block_first - 1]) + new_block + "".join(lines[block_last:])
    return new_source, None


def _merge(items):
    """Merge `from x import a` + `from x import b`, drop exact duplicates."""
    merged = []
    by_module = {}
    seen_plain = set()
    for imp in items:
        if imp.kind == "import":
            key = (imp.module, imp.names[0][1])
            if key in seen_plain and not imp.comments_above and not imp.trailing:
                continue
            seen_plain.add(key)
            merged.append(imp)
            continue
        target = by_module.get(imp.module)
        mergeable = not imp.comments_above and not imp.trailing and imp.names != [("*", None)]
        if target is not None and mergeable and target.names != [("*", None)]:
            for name in imp.names:
                if name not in target.names:
                    target.names.append(name)
            continue
        if mergeable or imp.module not in by_module:
            by_module[imp.module] = imp
        merged.append(imp)
    for imp in merged:
        if imp.kind == "from":
            imp.names = sorted(set(imp.names), key=_name_key)
    return merged


def organize_file(path, workspace=None, line_length=79, write=True):
    """Organize the imports of a file on disk, keeping its encoding and line endings."""
    from .clean import _read_source  # the same encoding detection as siren-clean
    source, encoding = _read_source(path)
    new_source, reason = organize(source, source_roots(path, workspace), line_length)
    if write and new_source != source:
        with io.open(path, "w", encoding=encoding, newline="") as f:
            f.write(new_source)
    return new_source != source, reason


def main():
    args = sys.argv[1:]
    check = "--check" in args
    paths = [a for a in args if a != "--check"]
    changed = 0
    for path in paths:
        did, reason = organize_file(path, write=not check)
        if reason:
            print(u"! %s (%s)" % (path, reason))
        elif did:
            changed += 1
            print(u"%s %s" % ("would organize" if check else "organized", path))
    sys.exit(1 if check and changed else 0)


if __name__ == "__main__":
    main()
