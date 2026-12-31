# -*- coding: utf-8 -*-
"""
Finds Siren Pro, which comes in the extension only and isn't in this
repository. Without it, nothing here does anything.

In the terminals it reaches, SIREN_PRO names its folder. For programs started
elsewhere, "Set Up for AI Assistants" makes Siren load in the project's
Python, and pro.json, beside the project's values, says where Siren Pro is.
"""
import io
import json
import os
import sys

from .core import EDITOR_EVENTS_ENV


def _find():
    """The folder of Siren Pro when it is active for this project, or None."""
    if sys.version_info < (3, 8):
        return None
    events = os.environ.get(EDITOR_EVENTS_ENV)
    if not os.environ.get("SIREN_PRO") and events:
        try:
            with io.open(os.path.join(os.path.dirname(events), "pro.json"), encoding="utf-8") as f:
                found = json.load(f)
            os.environ["SIREN_PRO"], os.environ["SIREN_PRO_STATE"] = found["python"], found["state"]
        except (KeyError, IOError, OSError, TypeError, ValueError):
            pass
    return os.environ.get("SIREN_PRO")


def load():
    """Start Siren Pro in this program. Never lets it break the program."""
    folder = _find()
    if folder:
        if folder not in sys.path:
            sys.path.append(folder)
        try:
            import siren_pro  # noqa: F401
        except Exception:
            pass


def tools():
    """What Siren Pro lets an AI assistant read in this project: {} without it."""
    try:
        load()
        from siren_pro import assistant
        return assistant.tools(os.path.dirname(os.environ[EDITOR_EVENTS_ENV]))
    except Exception:
        return {}
