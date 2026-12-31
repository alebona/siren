import os
import sys

if sys.version_info[0] >= 3:
    import builtins
else:
    import __builtin__ as builtins

from .core import (
    siren, trace, info, set_quiet, set_logfile, set_enabled, get_config,
    diff, breakpoint_debug, memory, catch,
)
from .http_patch import patch_requests, unpatch_requests, patch_httpx, unpatch_httpx
from .projects import choose_events
from .removed import report, profile, profile_block, perf_flush

__all__ = [
    "siren", "trace", "info", "set_quiet", "set_logfile", "set_enabled",
    "get_config", "diff", "breakpoint_debug", "memory", "catch",
    "patch_requests", "unpatch_requests", "patch_httpx", "unpatch_httpx",
    "report", "profile", "profile_block", "perf_flush",
]

builtins.siren = siren

siren.trace = trace
siren.info = info
siren.set_quiet = set_quiet
siren.set_logfile = set_logfile
siren.set_enabled = set_enabled
siren.get_config = get_config
siren.diff = diff
siren.breakpoint = breakpoint_debug
siren.memory = memory
siren.catch = catch
siren.patch_requests = patch_requests
siren.unpatch_requests = unpatch_requests
siren.patch_httpx = patch_httpx
siren.unpatch_httpx = unpatch_httpx
siren.report = report
siren.profile = profile
siren.profile_block = profile_block
siren.perf_flush = perf_flush


def _load_pro():
    """
    Siren Pro comes in the extension only. It names its folder in SIREN_PRO,
    in the terminals it reaches; without it, nothing here runs.
    """
    folder = os.environ.get("SIREN_PRO")
    if folder and sys.version_info >= (3, 8):
        sys.path.append(folder)
        try:
            import siren_pro  # noqa: F401
        except Exception:
            pass  # never let it break the user's program


choose_events()
_load_pro()
