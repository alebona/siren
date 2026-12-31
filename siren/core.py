# -*- coding: utf-8 -*-
from __future__ import print_function

import io
import pprint
import functools
import inspect
import linecache
import sys
import time
import os
import tokenize
import traceback
from datetime import datetime

try:
    import tracemalloc  # Python 3.4+ only
except ImportError:  # Python 2
    tracemalloc = None

from ._output import safe_print

try:
    text_type = unicode  # Python 2
except NameError:
    text_type = str  # Python 3

try:
    _read_input = raw_input  # Python 2
except NameError:
    _read_input = input  # Python 3

# time.perf_counter() doesn't exist on Python 2; time.time() is lower
# resolution but good enough for a debug timer.
_perf_counter = getattr(time, "perf_counter", time.time)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
COLOR = "\033[38;2;255;105;180m"
RESET = "\033[0m"
EMOJI = '🧜‍' #"🔱"

PROJECT_MARKERS = [
    ".git",
    "pyproject.toml",
    "setup.py",
    "requirements.txt",
    "manage.py",
]

# Global configuration
_SIREN_CONFIG = {
    "quiet": False,
    "logfile": None,
    "enabled": True,
}

def find_project_root(start_path):
    path = os.path.abspath(start_path)

    while True:
        for marker in PROJECT_MARKERS:
            if os.path.exists(os.path.join(path, marker)):
                return path

        parent = os.path.dirname(path)

        if parent == path:
            return None

        path = parent


_PREVIEW_ROWS = 10


def _describe_data(value):
    """
    (one-line summary, detailed text) for tables and arrays from pandas,
    polars and numpy, or None. Found by type name and module, never by
    importing those libraries, so siren stays light without them.

        DataFrame 1,250 rows x 4 columns: date, product, qty, price
        Series 'price' 1,250 values (float64)
        ndarray shape (3, 4) float64
    """
    kind = type(value)
    module = (getattr(kind, "__module__", "") or "").split(".")[0]
    name = kind.__name__
    try:
        if module in ("pandas", "polars") and name == "DataFrame":
            rows, cols = value.shape
            columns = [_ensure_text(str(c)) for c in list(value.columns)]
            shown = u", ".join(columns[:8]) + (u", …" if len(columns) > 8 else u"")
            summary = _fmt(u"DataFrame {:,} rows × {:,} columns: {}", rows, cols, shown)
            head = value.head(_PREVIEW_ROWS)
            table = _ensure_text(head.to_string() if hasattr(head, "to_string") else str(head))
            more = _fmt(u"\n… {:,} more rows", rows - _PREVIEW_ROWS) if rows > _PREVIEW_ROWS else u""
            return summary, summary + u"\n" + table + more
        if module in ("pandas", "polars") and name == "Series":
            label = getattr(value, "name", None)
            dtype = _ensure_text(str(getattr(value, "dtype", "")))
            count = len(value)
            summary = _fmt(
                u"Series {}{:,} values ({})", _fmt(u"'{}' ", _ensure_text(str(label))) if label is not None else u"", count, dtype
            )
            head = value.head(_PREVIEW_ROWS)
            body = _ensure_text(head.to_string() if hasattr(head, "to_string") else str(head))
            more = _fmt(u"\n… {:,} more values", count - _PREVIEW_ROWS) if count > _PREVIEW_ROWS else u""
            return summary, summary + u"\n" + body + more
        if module == "numpy" and name == "ndarray":
            summary = _fmt(u"ndarray shape {} {}", tuple(value.shape), _ensure_text(str(value.dtype)))
            return summary, summary + u"\n" + _ensure_text(repr(value))
    except Exception:
        return None  # an unusual subclass: fall back to the plain repr
    return None


def _is_simple(value):
    # text_type too: on Python 2 that's unicode, which most Django strings
    # are (database fields, forms, request data). Printed through repr they'd
    # show as u'Jos\xe9' instead of José.
    return isinstance(value, (int, float, str, text_type, bool, type(None)))


def _format_timestamp():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


# Where hosting services say what they are running.
_HOSTED = ("DYNO", "RENDER", "K_SERVICE", "AWS_LAMBDA_FUNCTION_NAME", "FLY_APP_NAME", "WEBSITE_INSTANCE_ID")
_ENVIRONMENTS = (
    "ENV", "ENVIRONMENT", "APP_ENV", "DJANGO_ENV", "FLASK_ENV", "FASTAPI_ENV", "PYTHON_ENV", "NODE_ENV",
    "VERCEL_ENV", "RAILWAY_ENVIRONMENT", "RAILWAY_ENVIRONMENT_NAME", "SENTRY_ENVIRONMENT",
)
_warned_production = False


def production():
    """
    The environment variable that says this is a production server, or None.
    A siren() call left behind must not show customers' data there. Read on
    every call, since projects load their .env after Python starts.
    SIREN_ENABLED=1 keeps Siren on, SIREN_ENABLED=0 turns it off anywhere.
    """
    choice = os.environ.get("SIREN_ENABLED")
    if choice:
        return "SIREN_ENABLED" if choice.lower() in ("0", "false", "no", "off") else None
    for name in _HOSTED:
        if os.environ.get(name):
            return name
    for name in _ENVIRONMENTS:
        if os.environ.get(name, "").lower() in ("production", "prod", "producao", "live"):
            return name
    return None


def _is_on():
    """Whether Siren may show anything here."""
    global _warned_production
    if not _SIREN_CONFIG["enabled"]:
        return False
    name = production()
    if name and not _warned_production and name != "SIREN_ENABLED":
        _warned_production = True
        sys.stderr.write("Siren is off: %s says this is production. Set SIREN_ENABLED=1 to use it anyway.\n" % name)
    return not name


def _print_output(text):
    """Handle output according to configuration (stdout or logfile)."""
    if _SIREN_CONFIG["quiet"] or not _is_on():
        return

    safe_print(text)

    if _SIREN_CONFIG["logfile"]:
        try:
            payload = text + "\n"
            if not isinstance(payload, text_type):
                payload = payload.decode("utf-8")
            with io.open(_SIREN_CONFIG["logfile"], "a", encoding="utf-8") as f:
                f.write(payload)
        except Exception:
            pass  # Silently fail on log write errors


# Set by the VS Code extension: path of a JSON-lines file it watches to show
# siren() values inline in the editor.
EDITOR_EVENTS_ENV = "SIREN_VSCODE_EVENTS"
MAX_EVENTS_FILE = 5000000  # the file starts again when it gets this big
MAX_EVENT_VALUE = 100000  # characters


def _emit_editor_event(frame, name, value_text, label=None, summary=None):
    _emit_at(frame.f_code.co_filename, frame.f_lineno, name, value_text, label, summary)


def _emit_at(filename, line, name, value_text, label=None, summary=None):
    path = os.environ.get(EDITOR_EVENTS_ENV)
    if not path or _SIREN_CONFIG["quiet"] or not _is_on():
        return
    try:
        import json

        from .redact import redact_event

        event = {
            "file": os.path.abspath(filename),
            "line": line,
            "name": _ensure_text(name),
            "value": _ensure_text(value_text)[:MAX_EVENT_VALUE],
            "label": label,
            "ts": _format_timestamp(),
        }
        if summary:
            # One line for the end of the code line; "value" keeps the detail.
            event["summary"] = _ensure_text(summary)
        # Hidden before it is written: the file never holds the secret.
        payload = json.dumps(redact_event(event), ensure_ascii=True) + "\n"
        if not isinstance(payload, text_type):
            payload = payload.decode("utf-8")
        full = os.path.exists(path) and os.path.getsize(path) > MAX_EVENTS_FILE
        with io.open(path, "w" if full else "a", encoding="utf-8") as f:
            f.write(payload)
    except Exception:
        pass  # never let editor integration break the user's program


def _ensure_text(value):
    """Decode byte strings to text so tokenize/io.StringIO work on Python 2,
    where source read from disk isn't decoded automatically."""
    if isinstance(value, text_type):
        return value
    try:
        return value.decode("utf-8")
    except UnicodeDecodeError:
        return value.decode("utf-8", "replace")


_PY2 = sys.version_info[0] < 3


def _fmt(template, *args):
    """
    str.format that also works with accented text on Python 2.

    There, a format string literal is bytes while names read from source
    (and unicode values) are text, and mixing them raises UnicodeEncodeError
    on the first non-ASCII character, e.g. siren("preços"). Decode every
    byte string first so the whole message is text. Python 3 is unchanged.
    """
    if not _PY2:
        return template.format(*args)
    text = lambda v: _ensure_text(v) if isinstance(v, bytes) else v
    return text(template).format(*[text(a) for a in args])


def _get_call_source(frame):
    filename = frame.f_code.co_filename
    lineno = frame.f_lineno

    line = linecache.getline(filename, lineno).strip()

    return line


def get_rel_path(frame):
    return _rel_path(frame.f_code.co_filename)


def _rel_path(caminho):
    root = find_project_root(caminho)

    if root:
        return os.path.relpath(caminho, root)

    return caminho


def _message(filename, line, text, name, label=None):
    """
    Print a message attributed to a place in the user's code (not to siren
    itself) and report it to the editor at that line. Used by siren.info and
    @siren.trace, whose messages would otherwise point inside siren/core.py.
    """
    if not _is_on():
        return
    prefix = _fmt("{}[{} SIREN {} {}:{}]{}", COLOR, EMOJI, _format_timestamp(), _rel_path(filename), line, RESET)
    if label:
        prefix += _fmt(" {}{}{}", COLOR, label, RESET)
    _print_output(_fmt("{} {}{}{}", prefix, COLOR, text, RESET))
    _emit_at(filename, line, name, text, label)


def _trace_message(target, text):
    """@siren.trace messages go to the decorated function's own line."""
    code = getattr(target, "__code__", None)
    if code is None:
        return info(text)
    _message(code.co_filename, code.co_firstlineno, text, getattr(target, "__name__", "?"), "trace")


def _extract_args(frame):
    filename = frame.f_code.co_filename
    lineno = frame.f_lineno

    try:
        lines = linecache.getlines(filename)
    except Exception:
        return []

    if not lines or lineno > len(lines):
        return []

    start = lineno - 1
    while start >= 0 and "siren" not in lines[start]:
        start -= 1

    if start < 0:
        return []

    source_lines = []
    paren_depth = 0
    saw_call = False

    for line in lines[start:]:
        source_lines.append(line)

        for char in line:
            if char == "(":
                paren_depth += 1
                saw_call = saw_call or "siren" in line
            elif char == ")":
                paren_depth -= 1

        if saw_call and paren_depth <= 0:
            break

    source = _ensure_text("".join(source_lines))

    try:
        tokens = list(tokenize.generate_tokens(io.StringIO(source).readline))
    except tokenize.TokenError:
        return []

    for index, token in enumerate(tokens):
        toknum, tokval, _, _, _ = token
        if toknum == tokenize.NAME and tokval == "siren":
            j = index + 1
            while j < len(tokens) and tokens[j][0] in (
                tokenize.NL,
                tokenize.NEWLINE,
                tokenize.INDENT,
                tokenize.DEDENT,
            ):
                j += 1

            if j >= len(tokens) or tokens[j][0] != tokenize.OP or tokens[j][1] != "(":
                continue

            depth = 0
            current = []
            parts = []
            k = j + 1

            while k < len(tokens):
                tn, tv, _, _, _ = tokens[k]

                if tn == tokenize.OP and tv == "(":
                    depth += 1
                    current.append(tv)
                elif tn == tokenize.OP and tv == ")":
                    if depth == 0:
                        break
                    depth -= 1
                    current.append(tv)
                elif tn == tokenize.OP and tv == "," and depth == 0:
                    parts.append("".join(current).strip())
                    current = []
                else:
                    if tn in (tokenize.NEWLINE, tokenize.NL):
                        current.append(" ")
                    elif tn in (tokenize.INDENT, tokenize.DEDENT):
                        pass
                    elif tn == tokenize.COMMENT:
                        pass
                    else:
                        current.append(tv)
                k += 1

            if current:
                parts.append("".join(current).strip())

            return [p for p in parts if p]

    return []


def _prefix(frame, label=None):

    lineno = frame.f_lineno

    base = _fmt("{}[{} SIREN {} {}:{}]{}", 
        COLOR,
        EMOJI,
        _format_timestamp(),
        get_rel_path(frame),
        lineno,
        RESET,
    )

    if label:
        base += _fmt(" {}{}{}", COLOR, label, RESET)

    return base


def siren(*values, **kwargs):
    """
    siren(x)
    siren(x, y)
    siren(x, label="BEFORE LOOP")
    siren(x, timeit=True)
    siren(x, quiet=True)
    siren(x, if_equals=5)
    siren(x, if_len_gt=100)
    """

    if not _is_on():
        if len(values) == 1:
            return values[0]
        return values

    # Check conditional filters
    if_equals = kwargs.get("if_equals")
    if_len_gt = kwargs.get("if_len_gt")
    if_len_lt = kwargs.get("if_len_lt")
    if_true = kwargs.get("if_true")
    if_false = kwargs.get("if_false")

    # Evaluate conditions
    if if_equals is not None:
        if len(values) != 1 or values[0] != if_equals:
            if len(values) == 1:
                return values[0]
            return values

    if if_len_gt is not None:
        if len(values) != 1 or not hasattr(values[0], "__len__") or len(values[0]) <= if_len_gt:
            if len(values) == 1:
                return values[0]
            return values

    if if_len_lt is not None:
        if len(values) != 1 or not hasattr(values[0], "__len__") or len(values[0]) >= if_len_lt:
            if len(values) == 1:
                return values[0]
            return values

    if if_true is not None:
        if not values[0]:
            if len(values) == 1:
                return values[0]
            return values

    if if_false is not None:
        if values[0]:
            if len(values) == 1:
                return values[0]
            return values

    frame = inspect.currentframe().f_back

    label = kwargs.get("label")
    timeit = kwargs.get("timeit", False)
    quiet = kwargs.get("quiet", False)

    start = None

    if timeit:
        start = time.time()

    args = _extract_args(frame)

    prefix = _prefix(frame, label)

    # Temporarily override quiet setting if specified
    original_quiet = _SIREN_CONFIG["quiet"]
    if quiet:
        _SIREN_CONFIG["quiet"] = True

    try:
        for i, v in enumerate(values):

            name = args[i] if i < len(args) else "?"

            summary = None
            described = _describe_data(v)
            if described:
                summary, text = described
            elif _is_simple(v):
                text = v if isinstance(v, text_type) else str(v)
            else:
                text = pprint.pformat(v)
            output = _fmt("{} {}{} = {}{}", prefix, COLOR, name, text, RESET)

            _print_output(output)
            _emit_editor_event(frame, name, text, label, summary)

        if timeit:
            elapsed = time.time() - start
            timer_output = _fmt("{}[{} SIREN TIME {}] {}{:.6f}s{}", 
                COLOR,
                EMOJI,
                _format_timestamp(),
                COLOR,
                elapsed,
                RESET,
            )
            _print_output(timer_output)

        if len(values) == 1:
            return values[0]

        return values
    finally:
        _SIREN_CONFIG["quiet"] = original_quiet

def _truncate_str(text, max_len=80):
    """Truncate long strings for readable trace output."""
    if len(text) <= max_len:
        return text
    return text[:max_len-3] + "..."


def _format_value_for_trace(value, max_len=80):
    """Format a value for trace output with truncation."""
    if _is_simple(value):
        # str() on Python 2 unicode with accents raises UnicodeEncodeError.
        return value if isinstance(value, text_type) else str(value)
    text = pprint.pformat(value)
    return _truncate_str(text, max_len)


def _format_trace_args(func, args, kwargs):
    try:
        if hasattr(inspect, "signature"):
            signature = inspect.signature(func)
            bound = signature.bind_partial(*args, **kwargs)
            bound.apply_defaults()
            arguments = bound.arguments.items()
        else:
            # Python 2 has no inspect.signature; getcallargs is the closest
            # equivalent for binding args/kwargs to parameter names.
            arguments = inspect.getcallargs(func, *args, **kwargs).items()

        parts = []

        for name, value in arguments:
            formatted = _format_value_for_trace(value, max_len=60)
            parts.append(_fmt("{}={}", name, formatted))

        return ", ".join(parts)
    except (TypeError, ValueError):
        parts = [repr(value) for value in args]
        parts += [_fmt("{}={}", name, repr(value)) for name, value in kwargs.items()]
        return ", ".join(parts)


def _exception_text(e):
    """The exception's message as text. On Python 2, str() raises on a
    unicode message with accents, e.g. Django's ValidationError(u"preço")."""
    if not _PY2:
        return str(e)
    try:
        return unicode(e)  # noqa: F821 (Python 2 only)
    except Exception:
        return _ensure_text(repr(e))


def _is_async(func):
    check = getattr(inspect, "iscoroutinefunction", None)  # Python 3.5+
    return bool(check and check(func))


def _wrap(target, before, after, on_error):
    """
    Wrap `target` so state = before(args, kwargs) runs first, then
    after(result, state) on success or on_error(exception, state) on
    failure (the exception is always re-raised), keeping the function's
    name, docstring and signature (functools.wraps). Frameworks depend on
    those: Flask names routes after the function, FastAPI reads its
    parameters. Coroutine functions (async def views) get an async wrapper
    that awaits them.
    """
    if _is_async(target):
        from ._async import wrap_async  # Python 3 only: async syntax
        return wrap_async(target, before, after, on_error)

    @functools.wraps(target)
    def wrapper(*args, **kwargs):
        state = before(args, kwargs)
        try:
            result = target(*args, **kwargs)
        except Exception as e:
            on_error(e, state)
            raise
        after(result, state)
        return result

    return wrapper


def trace(func=None, **options):
    """
    Decorator to display function entry and exit automatically.

    Usage:
        @siren.trace
        def foo(...):
            ...

    Optional configuration:
        @siren.trace(timeit=True, show_args=False, show_type=True)
    """
    timeit = options.get("timeit", True)
    show_args = options.get("show_args", True)
    show_return = options.get("show_return", True)
    show_type = options.get("show_type", True)

    def decorator(target):
        def before(args, kwargs):
            arg_text = _format_trace_args(target, args, kwargs) if show_args else ""
            call_label = _fmt("Calling {}", target.__name__)
            call_label += _fmt("({})", arg_text) if arg_text else "()"
            _trace_message(target, call_label)
            return _perf_counter() if timeit else None

        def on_error(e, start):
            _trace_message(target, _fmt("Exception in {} -> {}: {}", target.__name__, type(e).__name__, _exception_text(e)))

        def after(result, start):
            elapsed_text = _fmt(" ({:.6f}s)", _perf_counter() - start) if timeit else ""
            if show_return and result is not None:
                result_text = _format_value_for_trace(result, max_len=100)
                type_text = _fmt(" [{}]", type(result).__name__) if show_type else ""
                _trace_message(target, _fmt("Returned from {} -> {}{}{}", target.__name__, result_text, type_text, elapsed_text))
            elif show_return and result is None and timeit:
                _trace_message(target, _fmt("Completed {} (None){}", target.__name__, elapsed_text))

        return _wrap(target, before, after, on_error)

    if func is None:
        return decorator

    return decorator(func)


def info(*args, **kwargs):
    """
    A plain message with file and line, without "name =":
    siren.info("cache warmed", label="startup"). Returns its argument(s),
    like siren().
    """
    frame = inspect.currentframe().f_back
    parts = []
    for value in args:
        if isinstance(value, (bytes, text_type)):
            parts.append(_ensure_text(value))
        elif _is_simple(value):
            parts.append(_ensure_text(str(value)))
        else:
            parts.append(_ensure_text(pprint.pformat(value)))
    _message(frame.f_code.co_filename, frame.f_lineno, u" ".join(parts), "info", kwargs.get("label"))
    if len(args) == 1:
        return args[0]
    return args


def set_quiet(enabled=True):
    """Enable or disable output (quiet mode)."""
    _SIREN_CONFIG["quiet"] = enabled


def set_logfile(filepath):
    """Set a file to log all siren output to."""
    _SIREN_CONFIG["logfile"] = filepath


def set_enabled(enabled=True):
    """Enable or disable siren completely."""
    _SIREN_CONFIG["enabled"] = enabled


def get_config():
    """Get current siren configuration."""
    return _SIREN_CONFIG.copy()


def diff(obj1, obj2, label="DIFF"):
    """
    Compare two objects and display differences.
    
    Usage:
        before = {"name": "Alice", "age": 30}
        after = {"name": "Alice", "age": 31, "city": "NYC"}
        siren.diff(before, after)
    """
    frame = inspect.currentframe().f_back
    prefix = _prefix(frame, label)

    if type(obj1) != type(obj2):
        _print_output(_fmt("{} {}Type mismatch: {} vs {}{}", 
            prefix, COLOR, type(obj1).__name__, type(obj2).__name__, RESET
        ))
        return

    if isinstance(obj1, dict) and isinstance(obj2, dict):
        all_keys = set(obj1.keys()) | set(obj2.keys())

        for key in sorted(all_keys):
            if key not in obj1:
                _print_output(_fmt("{} {}[+] {}: {} (new){}", 
                    prefix, COLOR, key, pprint.pformat(obj2[key]), RESET
                ))
            elif key not in obj2:
                _print_output(_fmt("{} {}[-] {}: {} (removed){}", 
                    prefix, COLOR, key, pprint.pformat(obj1[key]), RESET
                ))
            elif obj1[key] != obj2[key]:
                _print_output(
                    _fmt("{} {}[~] {}: {} → {} (changed){}", 
                        prefix, COLOR, key, pprint.pformat(obj1[key]), pprint.pformat(obj2[key]), RESET
                    )
                )

    elif isinstance(obj1, (list, tuple)) and isinstance(obj2, (list, tuple)):
        max_len = max(len(obj1), len(obj2))

        for i in range(max_len):
            if i >= len(obj1):
                _print_output(_fmt("{} {}[+] [{}]: {} (new){}", 
                    prefix, COLOR, i, pprint.pformat(obj2[i]), RESET
                ))
            elif i >= len(obj2):
                _print_output(_fmt("{} {}[-] [{}]: {} (removed){}", 
                    prefix, COLOR, i, pprint.pformat(obj1[i]), RESET
                ))
            elif obj1[i] != obj2[i]:
                _print_output(
                    _fmt("{} {}[~] [{}]: {} → {} (changed){}", 
                        prefix, COLOR, i, pprint.pformat(obj1[i]), pprint.pformat(obj2[i]), RESET
                    )
                )

    else:
        if obj1 == obj2:
            _print_output(_fmt("{} {}No differences{}", prefix, COLOR, RESET))
        else:
            _print_output(_fmt("{} {}Before: {}{}", prefix, COLOR, pprint.pformat(obj1), RESET))
            _print_output(_fmt("{} {}After: {}{}", prefix, COLOR, pprint.pformat(obj2), RESET))


def breakpoint_debug():
    """
    Interactive debugger with siren context.
    Pauses execution and allows inspection.
    
    Usage:
        x = 42
        siren.breakpoint()  # Pauses here
    """
    if not _is_on():
        return
    frame = inspect.currentframe().f_back
    prefix = _prefix(frame, "BREAKPOINT")

    local_vars = frame.f_locals
    _print_output(_fmt("{} {}=== BREAKPOINT ==={}", prefix, COLOR, RESET))
    _print_output(_fmt("{} {}Locals:{}", prefix, COLOR, RESET))

    for name, value in sorted(local_vars.items()):
        if not name.startswith("_"):
            formatted = _format_value_for_trace(value, max_len=80)
            _print_output(_fmt("{} {}  {} = {}{}", prefix, COLOR, name, formatted, RESET))

    _print_output(_fmt("{} {}Press Ctrl+C to continue or 'd' for debugger...{}", prefix, COLOR, RESET))

    try:
        if sys.stdin.isatty():
            response = _read_input(">>> ").strip()
            if response.lower() == "d":
                import pdb
                pdb.set_trace()
    except (EOFError, KeyboardInterrupt):
        pass

    _print_output(_fmt("{} {}Continuing execution...{}", prefix, COLOR, RESET))


def _format_bytes(num_bytes):
    value = float(num_bytes)
    for unit in ("B", "KB", "MB", "GB"):
        if value < 1024.0:
            return _fmt("{:.1f}{}", value, unit)
        value /= 1024.0
    return _fmt("{:.1f}TB", value)


def memory(label=None, top=0):
    """
    Print current/peak memory used since the first call.

    Python only counts what is created after the counting starts, so the
    first call has no number to show. Call it before and after the code.

    Usage:
        siren.memory()       # starts counting
        siren.memory()       # what the code in between uses
        siren.memory(top=5)  # also show the top 5 allocation sites
    """
    frame = inspect.currentframe().f_back
    prefix = _prefix(frame, label or "MEMORY")

    if tracemalloc is None:
        _print_output(_fmt("{} {}memory() requires Python 3.4+ (tracemalloc unavailable){}", prefix, COLOR, RESET))
        return

    if not tracemalloc.is_tracing():
        tracemalloc.start()
        _print_output(_fmt(
            "{} {}counting from here on; what was already in memory isn't included. Call siren.memory() again after the code you want to measure{}",
            prefix, COLOR, RESET
        ))
        return

    current, peak = tracemalloc.get_traced_memory()
    _print_output(_fmt("{} {}current={} peak={}{}", 
        prefix, COLOR, _format_bytes(current), _format_bytes(peak), RESET
    ))

    if top > 0:
        snapshot = tracemalloc.take_snapshot()
        for stat in snapshot.statistics("lineno")[:top]:
            _print_output(_fmt("{} {}  {}{}", prefix, COLOR, stat, RESET))


class _CatchContext(object):
    def __init__(self, label=None):
        self.label = label

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, exc_tb):
        if exc_type is None:
            return False

        frame = inspect.currentframe().f_back
        prefix = _prefix(frame, self.label or "EXCEPTION")

        formatted = traceback.format_exception(exc_type, exc_value, exc_tb)
        for line in "".join(formatted).rstrip("\n").split("\n"):
            _print_output(_fmt("{} {}{}{}", prefix, COLOR, line, RESET))

        return False  # never suppress the exception


def catch(label=None):
    """
    Context manager that prints a siren-formatted traceback on exception,
    then re-raises it (never swallows errors).

    Usage:
        with siren.catch():
            risky_call()
    """
    return _CatchContext(label)


siren.trace = trace
siren.set_quiet = set_quiet
siren.set_logfile = set_logfile
siren.set_enabled = set_enabled
siren.get_config = get_config
siren.diff = diff
siren.breakpoint = breakpoint_debug
siren.info = info
siren.memory = memory
siren.catch = catch