# -*- coding: utf-8 -*-
"""
Hide what looks like a password, token or key before an AI assistant reads
it. It goes by names (password, api_key...) and by well-known token shapes,
so a secret in an ordinary-looking variable can still get through.
"""
import io
import re

HIDDEN = u"[hidden by Siren]"

_WORDS = (
    u"passw|passphrase|pwd|senha|contrase|secret|segredo|token|credential|credencia|"
    u"api[_-]?key|private[_-]?key|access[_-]?key|authoriz|cookie|session[_-]?id|jwt|"
    u"database[_-]?url|connection[_-]?string"
)
# "key" and "signing_key", but not "keyboard", "monkey" or "d.keys()".
_SECRET_NAME = re.compile(u"%s|(?<![a-z])key(?![a-z])" % _WORDS, re.IGNORECASE)
_CAMEL_KEY = re.compile(u"[a-z]Key(?![a-z])")

# Every pattern starts where a word starts and bounds its prefix: without
# that, a long value with no secret in it takes minutes to scan.
_IDENT = u"(?<![\\w.-])(?:[\\w.-]*(?:%s)[\\w.-]*|(?:[\\w.-]*[_.-])?key(?![\\w.-]))" % _WORDS
_STRING = u"""[bBuU]?\\\\{0,8}(?:"(?:\\\\.|[^"\\\\])*"|'(?:\\\\.|[^'\\\\])*')"""
_KEY = _IDENT + u"""\\\\{0,8}["']?"""
# A string, a bracketed group, or the rest up to a separator. The last
# branch also covers a string or group cut off before its end.
_VALUE = u"(?:%s|\\[[^\\]]*\\]|\\([^)]*\\)|\\{[^}]*\\}|[\"'\\[({][^\\n]*|[^\\s,;&)}\\]][^\\n,;&)}\\]]*)" % _STRING
# password='x', "password": "x", password: x -> y (a change)
_PAIR = re.compile(
    u"(%s\\s*(?:=|:)\\s*)%s(?:\\s*(?:->|\u2192)\\s*%s)?" % (_KEY, _VALUE, _VALUE), re.IGNORECASE)
# ('password', 'x')
_TUPLE = re.compile(u"""(["']%s["']\\s*,\\s*)%s""" % (_IDENT, _VALUE), re.IGNORECASE)
# In source code only a literal is a secret: `password = os.environ["X"]` isn't.
_CODE_PAIR = re.compile(u"(%s\\]?\\s*(?:=|:|,)\\s*)%s" % (_KEY, _STRING), re.IGNORECASE)

_SHAPES = [
    (re.compile(u"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?(?:-----END [A-Z ]*PRIVATE KEY-----|\\Z)", re.DOTALL), HIDDEN),
    (re.compile(u"\\b(Bearer|Basic)\\s+[\\w.~+/=-]{8,}", re.IGNORECASE), u"\\1 " + HIDDEN),
    (re.compile(u"\\b(\\w[\\w+.-]{0,30}://[^\\s:/@]*:)[^\\s/@]+@"), u"\\1" + HIDDEN + u"@"),
    (re.compile(
        u"\\b(?:(?:sk|pk|rk|whsec)[_-][\\w-]{16,}|gh[a-z]_\\w{20,}|github_pat_\\w{20,}|glpat-[\\w-]{16,}|"
        u"xox[a-z]-[\\w-]{10,}|A[KS]IA[A-Z0-9]{16}|AIza[\\w-]{30,}|eyJ[\\w-]{8,}\\.[\\w-]+(?:\\.[\\w-]*)?)"), HIDDEN),
]


def looks_secret(name):
    return bool(name and (_SECRET_NAME.search(name) or _CAMEL_KEY.search(name)))


def redact_text(text, code=False):
    """Hide the secrets inside a value, or inside source code."""
    for pattern, replacement in _SHAPES:
        text = pattern.sub(replacement, text)
    if code:
        return _CODE_PAIR.sub(u"\\1" + HIDDEN, text)
    return _TUPLE.sub(u"\\1" + HIDDEN, _PAIR.sub(u"\\1" + HIDDEN, text))


def _source(event):
    """The code of a call whose captured name can't be trusted, or ""."""
    try:
        with io.open(event["file"], encoding="utf-8", errors="replace") as f:
            lines = f.read().splitlines()
        first = event["line"] - 1
        if event.get("name") == u"?":  # the call may continue on the next lines
            return u"\n".join(lines[first:first + 5])
        # With several calls on a line, all get the name of the first one.
        return lines[first] if lines[first].count(u"siren") > 1 else u""
    except (IOError, OSError, IndexError, KeyError, TypeError):
        return u""


def redact_event(event):
    """A copy of a captured value with its secrets hidden."""
    event = dict(event)
    hide = looks_secret(event.get("name")) or looks_secret(event.get("label")) or looks_secret(_source(event))
    for field in ("value", "summary"):
        if event.get(field):
            event[field] = HIDDEN if hide else redact_text(event[field])
    # The name is the code between the parentheses, which can hold a literal.
    for field in ("name", "label"):
        if event.get(field):
            event[field] = redact_text(event[field], code=True)
    return event
