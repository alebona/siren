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
`import a, b` is split; `from x import a` and `from x import b` are merged,
while `from x import a as b` keeps a line of its own (isort's default);
long lines are wrapped in parentheses.

The block of top-level imports at the top of the file is organized. A
try/except (or if/else) that only imports, like the classic

    try:
        from django.utils.translation import ugettext as _
    except ImportError:
        from django.utils.translation import gettext as _

is part of the block: it moves as a unit, kept exactly as written, sorted by
its first import. The block ends at the first other statement; imports inside
functions stay where they are, and nothing is removed. Optionally a comment
heads each group (`# Standard library`, ...).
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


SECTION_NAMES = {
    "future": FUTURE,
    "stdlib": STDLIB_SECTION,
    "third_party": THIRD_PARTY,
    "first_party": FIRST_PARTY,
    "relative": RELATIVE,
}


# The group comments in the languages of the extension (its own copy is in
# vscode/l10n and organizeImports.ts).
HEADINGS = {
    "en": {"stdlib": u"Standard library", "third_party": u"Third party",
           "first_party": u"This project", "relative": u"Relative imports"},
    "pt": {"stdlib": u"Biblioteca padr\xe3o", "third_party": u"Terceiros",
           "first_party": u"Projeto", "relative": u"Imports relativos"},
    "es": {"stdlib": u"Biblioteca est\xe1ndar", "third_party": u"Terceros",
           "first_party": u"Proyecto", "relative": u"Imports relativos"},
}


class _Guarded(object):
    """A try/except or if/else that only imports, moved as written."""

    guarded = True

    def __init__(self, lines, first_import, comments_above):
        self.lines = lines                    # the block's lines, as written
        self.kind = first_import.kind
        self.module = first_import.module
        self.names = first_import.names
        self.comments_above = comments_above
        self.trailing = None


def _first_word(stmt):
    tok = stmt[2][0]
    return (tok[1] if tok[0] == tokenize.NAME else None), tok[2][1]


def _guarded_block(statements, index):
    """
    If statements[index] starts a top-level try/if whose bodies only import
    (or pass), return (index after it, its import statements); else None.
    """
    word, col = _first_word(statements[index])
    if col != 0 or word not in ("try", "if"):
        return None
    continuations = ("except", "else", "finally") if word == "try" else ("elif", "else")
    imports = []
    j = index + 1
    while j < len(statements):
        w, c = _first_word(statements[j])
        if c == 0:
            if w in continuations:
                j += 1
                continue
            break
        if w in ("import", "from"):
            imports.append(statements[j])
        elif w != "pass":
            return None
        j += 1
    return (j, imports) if imports else None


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


_NOT_SOURCE = ("venv", "env", "node_modules", "site-packages", "__pycache__")


def _project_top(folder, workspace):
    """The project's outermost folder above `folder`: the workspace when it is
    inside it, else the Git repository, else the nearest one with a file that
    marks a Python project. None when nothing tells."""
    marked = None
    probe = folder
    while True:
        if workspace and os.path.normcase(probe) == os.path.normcase(os.path.abspath(workspace)):
            return probe
        if os.path.exists(os.path.join(probe, ".git")):
            return probe
        if marked is None and any(os.path.exists(os.path.join(probe, name)) for name in
                                  ("manage.py", "pyproject.toml", "setup.py", "requirements.txt")):
            marked = probe
        parent = os.path.dirname(probe)
        if parent == probe:
            return marked
        probe = parent


def nearby_folders(path, workspace=None):
    """
    Other folders of the project that may be on sys.path (src/, or apps/ added
    by the Django settings): the ones from the file up to the project's top,
    and those directly inside them. Packages don't count: what is inside one
    isn't imported by its bare name.
    """
    tops = [os.path.abspath(workspace)] if workspace else []
    if path:
        probe = os.path.dirname(os.path.abspath(path))
        top = _project_top(probe, workspace)
        while top and probe != top:
            tops.append(probe)
            probe = os.path.dirname(probe)
        if top:
            tops.append(top)
    folders = []
    for top in tops:
        try:
            inside = [os.path.join(top, name) for name in sorted(os.listdir(top))
                      if not name.startswith(".") and name not in _NOT_SOURCE]
        except OSError:
            continue
        for folder in [top] + [f for f in inside if os.path.isdir(f)]:
            if folder not in folders and not os.path.exists(os.path.join(folder, "__init__.py")) \
                    and not os.path.exists(os.path.join(folder, "pyvenv.cfg")):
                folders.append(folder)
    return folders


def _has_module(folder, module):
    target = os.path.join(folder, *module.split("."))
    if os.path.isfile(target + ".py"):
        return True
    return os.path.isdir(target) and any(name.endswith(".py") for name in os.listdir(target))


def _is_installed(module):
    return any(_has_module(folder, module) for folder in sys.path
               if folder.rstrip("/\\").endswith(("site-packages", "dist-packages")))


def _section(module, stdlib, local, nearby=()):
    if module == "__future__":
        return FUTURE
    if module.startswith("."):
        return RELATIVE
    top = module.split(".")[0]
    if top in stdlib:
        return STDLIB_SECTION
    if top in local:
        return FIRST_PARTY
    # Less certain than `local`, so an installed package of that name wins.
    if any(_has_module(folder, module) for folder in nearby) and not _is_installed(module):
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


def organize(source, roots=(), line_length=79, headings=None, strip_headings=(), nearby=()):
    """
    Return (new_source, reason). new_source is `source` unchanged when the
    imports are already in order, or when reason (a short sentence) says
    why the file was left alone.

    headings: {"stdlib": "Standard library", ...} (keys from SECTION_NAMES)
    puts `# <text>` above each group. strip_headings: other heading texts
    (other languages) to drop when found, so switching language doesn't
    leave the old ones behind.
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
    # The block: imports, and try/if blocks that only import, until anything else.
    block = []  # (first_row, last_row, stmt_tokens, inner import statements or None)
    while index < len(statements):
        stmt = statements[index]
        if is_import(stmt):
            block.append((stmt[0], stmt[1], stmt[2], None))
            index += 1
            continue
        guarded = _guarded_block(statements, index)
        if guarded is None:
            break
        end, inner = guarded
        block.append((stmt[0], statements[end - 1][1], None, inner))
        index = end

    text_of = lambda row: lines[row - 1].rstrip("\r\n")
    if any("isort:skip" in text_of(r).replace(" ", "") or "isort:off" in text_of(r).replace(" ", "")
           for first, last, _, _ in block for r in range(first, last + 1)):
        return source, "an isort: skip / isort: off marker"

    headings = dict((SECTION_NAMES[k], v) for k, v in (headings or {}).items() if k in SECTION_NAMES)
    known_headings = set(u"# " + h for h in list(strip_headings) + list(headings.values()))

    # Comment lines between imports belong to the import below them and move
    # with it; the ones above the first import stay where they are (except
    # group headings, which are rewritten).
    imports = []
    try:
        previous_end = block[0][0] - 1
        for first, last, stmt_tokens, inner in block:
            above = [text_of(r) for r in range(previous_end + 1, first) if r in comment_rows]
            if headings:
                above = [c for c in above if c.strip() not in known_headings]
            if inner is None:
                imports.extend(_parse(stmt_tokens, above))
            else:
                first_import = _parse(inner[0][2], [])[0]
                imports.append(_Guarded([text_of(r) for r in range(first, last + 1)], first_import, above))
            previous_end = last
    except Skip as e:
        return source, str(e)
    block_first = block[0][0]
    block_last = block[-1][1]
    if headings:
        while block_first > 1 and text_of(block_first - 1).strip() in known_headings:
            block_first -= 1

    stdlib = _stdlib()
    local = _local_names(roots)
    sections = {}
    for imp in imports:
        sections.setdefault(_section(imp.module, stdlib, local, nearby), []).append(imp)

    def order(imp):
        return (_module_key(imp.module), _name_key(imp.names[0]) if imp.names else ())

    rendered = []
    for section in sorted(sections):
        items = _merge(sections[section])
        plain = sorted((i for i in items if i.kind == "import"), key=order)
        froms = sorted((i for i in items if i.kind == "from"), key=order)
        group = [u"# " + headings[section]] if section in headings else []
        for imp in plain + froms:
            if getattr(imp, "guarded", False):
                group.extend(list(imp.comments_above) + imp.lines)
            else:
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
    """
    Merge `from x import a` + `from x import b`, drop exact duplicates. Names
    imported with `as` get a line of their own, as isort does by default.
    """
    split = []
    for imp in items:
        aliased = [n for n in getattr(imp, "names", []) if n[1]]
        if getattr(imp, "guarded", False) or imp.kind != "from" or not aliased or len(imp.names) == 1:
            split.append(imp)
            continue
        plain = [n for n in imp.names if not n[1]]
        parts = ([plain] if plain else []) + [[n] for n in aliased]
        for k, names in enumerate(parts):
            split.append(_Import(
                "from", imp.module, names,
                imp.comments_above if k == 0 else [],
                imp.trailing if k == len(parts) - 1 else None,
            ))
    merged = []
    by_module = {}
    seen_plain = set()
    seen_alias = set()
    for imp in split:
        if getattr(imp, "guarded", False):
            merged.append(imp)
            continue
        if imp.kind == "from" and imp.names[0][1]:
            key = (imp.module, tuple(imp.names))
            if key in seen_alias and not imp.comments_above and not imp.trailing:
                continue
            seen_alias.add(key)
            merged.append(imp)
            continue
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
        if imp.kind == "from" and not getattr(imp, "guarded", False):
            imp.names = sorted(set(imp.names), key=_name_key)
    return merged


def _comments_language(source):
    """The language of the group comments the file already has, or None."""
    lines = [line.strip() for line in source.splitlines()]
    for above, line in zip(lines, lines[1:]):
        if above.startswith("#") and line.split(" ")[0] in ("import", "from", "try:", "if"):
            for language, headings in sorted(HEADINGS.items()):
                if above[1:].strip() in headings.values():
                    return language
    return None


def organize_file(path, workspace=None, line_length=79, write=True, comments=None):
    """Organize the imports of a file on disk, keeping its encoding and line
    endings. comments: the language of the group comments ("en", "pt", "es");
    without it, a file that has them keeps them."""
    from .clean import _read_source  # the same encoding detection as siren-clean
    source, encoding = _read_source(path)
    every_heading = [text for headings in HEADINGS.values() for text in headings.values()]
    new_source, reason = organize(
        source, source_roots(path, workspace), line_length, nearby=nearby_folders(path, workspace),
        headings=HEADINGS.get(comments or _comments_language(source)), strip_headings=every_heading)
    if write and new_source != source:
        data = new_source.encode(encoding)  # before opening: an error here leaves the file as it was
        with io.open(path, "wb") as f:
            f.write(data)
    return new_source != source, reason


def main():
    """python -m siren.imports [--check] [--comments en|pt|es] FILE..."""
    args = sys.argv[1:]
    check = "--check" in args
    comments = None
    if "--comments" in args:
        at = args.index("--comments")
        comments = args[at + 1] if at + 1 < len(args) else None
        if comments not in HEADINGS:
            print("--comments needs a language: %s" % ", ".join(sorted(HEADINGS)))
            sys.exit(2)
        del args[at:at + 2]
    paths = [a for a in args if a != "--check"]
    changed = 0
    for path in paths:
        did, reason = organize_file(path, workspace=os.getcwd(), write=not check, comments=comments)
        if reason:
            print(u"! %s (%s)" % (path, reason))
        elif did:
            changed += 1
            print(u"%s %s" % ("would organize" if check else "organized", path))
    sys.exit(1 if check and changed else 0)


if __name__ == "__main__":
    main()
