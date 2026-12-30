# -*- coding: utf-8 -*-
"""
Hide what looks like a password, token, key or personal document before a
value is written to the editor's file. It goes by names (password, api_key,
cpf...) and by well-known shapes, so a secret in an ordinary-looking variable
can still get through.
"""
import linecache
import re

HIDDEN = u"[hidden by Siren]"

_WORDS = (
    u"passw|passphrase|pwd|senha|contrase|secret|segredo|token|credential|credencia|"
    u"api[_-]?key|private[_-]?key|access[_-]?key|authoriz|cookie|session[_-]?id|jwt|"
    u"database[_-]?url|connection[_-]?string|webhook[_-]?url|access[_-]?code|two[_-]?factor|"
    u"card[_-]?number|numero[_-]?(?:do[_-]?)?cartao|codigo[_-]?(?:de[_-]?)?acesso|"
    u"chave[_-](?:api|pix|acesso|secreta|privada)"
)
# Too short to look for inside other words: only as the last part of a name,
# as in "user_pass" and "form.pin", never "passed" or "pin_id".
_SHORT = (
    u"pass|pw|pin|cvv|cvc|otp|auth|creds?|dsn|salt|chave|clave|cpf|rg|ssn|cartao"
)
# "key" and "signing_key", but not "keyboard", "monkey" or "d.keys()".
_SECRET_NAME = re.compile(u"%s|(?<![a-z])key(?![a-z])" % _WORDS, re.IGNORECASE)
_SHORT_NAME = re.compile(u"(?<![^\\W_])(?:%s)(?!\\w)" % _SHORT, re.IGNORECASE)
_CAMEL_KEY = re.compile(u"[a-z](?:Key|Pass|Pin|Cvv|Cvc|Otp|Auth|Cpf)(?![a-z])")
_PASS_STATEMENT = re.compile(u"(?:^|:)\\s*pass\\b", re.MULTILINE)

# Every pattern starts where a word starts and bounds its prefix: without
# that, a long value with no secret in it takes minutes to scan.
_IDENT = u"(?<![\\w.-])(?:[\\w.-]*(?:%s)[\\w.-]*|(?:[\\w.-]*[_.-])?(?:key|%s)(?![\\w.-]))" % (_WORDS, _SHORT)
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
        u"xox[a-z]-[\\w-]{10,}|A[KS]IA[A-Z0-9]{16}|AIza[\\w-]{30,}|eyJ[\\w-]{8,}\\.[\\w-]+(?:\\.[\\w-]*)?|"
        u"ya29\\.[\\w-]{20,}|GOCSPX-[\\w-]{20,}|EAA[A-Za-z0-9]{30,}|SG\\.[\\w-]{16,}\\.[\\w-]{16,}|"
        u"re_(?=[A-Za-z_]*[0-9])\\w{16,}|(?:APP_USR|TEST)-\\d{6,}-[\\w-]{10,}|hf_[A-Za-z0-9]{20,}|npm_[A-Za-z0-9]{30,}|"
        u"pypi-[\\w-]{20,}|sb[a-z]*_(?:secret_)?[A-Za-z0-9]{20,}|dop_v1_\\w{20,}|shp[a-z]{2}_\\w{20,}|"
        u"(?:pbkdf2|argon2|bcrypt|scrypt)\\w*\\$[^\\s'\"]+)"), HIDDEN),
    (re.compile(u"\\$2[aby]\\$\\d\\d\\$[./\\w]{53}"), HIDDEN),
    (re.compile(u"(?<!\\d)\\d{8,10}:AA[\\w-]{30,}"), HIDDEN),  # Telegram
    (re.compile(u"(hooks\\.slack\\.com/services/|discord(?:app)?\\.com/api/webhooks/)[\\w/-]+", re.IGNORECASE), u"\\1" + HIDDEN),
]

_EMAIL = re.compile(u"(?<![\\w.+-])(\\w)[\\w.+-]{0,63}@(\\w[\\w-]{0,62}(?:\\.\\w[\\w-]{0,62})+)")
_CPF = re.compile(u"(?<![\\w.-])(\\d{3}\\.\\d{3}\\.\\d{3}-|\\d{9})(\\d\\d)(?!\\w|[.-]\\d)")
_CARD = re.compile(u"(?<![\\w.-])[3-6]\\d{3}(?:[ -]?\\d){9,12}(?!\\w|[.-]\\d)")


def _is_cpf(digits):
    def check(size):
        total = sum(int(d) * (size + 1 - i) for i, d in enumerate(digits[:size]))
        return total * 10 % 11 % 10 == int(digits[size])
    return len(set(digits)) > 1 and check(9) and check(10)


def _mask_cpf(match):
    # Written with its dots it can only be a CPF; 11 digits in a row could be
    # any number, so there the check digits decide.
    if match.group(1).isdigit() and not _is_cpf(match.group(0)):
        return match.group(0)
    return u"***.***.***-" + match.group(2)


def _mask_card(match):
    digits = re.sub(u"\\D", u"", match.group(0))
    total = sum(sum(divmod(int(d) * (1 + i % 2), 10)) for i, d in enumerate(reversed(digits)))
    return match.group(0) if total % 10 else u"**** " + digits[-4:]


def mask_personal(text):
    """Keep enough of an e-mail, CPF or card to recognize it, and no more."""
    text = _EMAIL.sub(u"\\1***@\\2", text)
    return _CARD.sub(_mask_card, _CPF.sub(_mask_cpf, text))


def looks_secret(name):
    return bool(name and (_SECRET_NAME.search(name) or _SHORT_NAME.search(name) or _CAMEL_KEY.search(name)))


def redact_text(text, code=False):
    """Hide the secrets inside a value, or inside source code."""
    for pattern, replacement in _SHAPES:
        text = pattern.sub(replacement, text)
    if code:
        return _CODE_PAIR.sub(u"\\1" + HIDDEN, text)
    return mask_personal(_TUPLE.sub(u"\\1" + HIDDEN, _PAIR.sub(u"\\1" + HIDDEN, text)))


def _source(event):
    """The code of a call whose captured name can't be trusted, or ""."""
    try:
        linecache.checkcache(event["file"])
        lines = linecache.getlines(event["file"])
        first = event["line"] - 1
        # The call may continue on the next lines.
        source = "".join(lines[first:first + 5]) if event.get("name") == u"?" else lines[first]
        # With several calls on a line, all get the name of the first one.
        if event.get("name") != u"?" and source.count("siren") < 2:
            return u""
        if isinstance(source, bytes):  # Python 2
            source = source.decode("utf-8", "replace")
        return _PASS_STATEMENT.sub(u"", source)
    except (IndexError, KeyError, TypeError):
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
            event[field] = mask_personal(redact_text(event[field], code=True))
    return event
