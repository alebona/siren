# -*- coding: utf-8 -*-
"""
Which editor window gets the values of a program started outside VS Code.

"Enable for This Python Environment" can be on in several projects, or in a
Python that several projects share. The extension keeps a JSON file, named by
SIREN_VSCODE_PROJECTS, with the events file of each project folder, so the
values of one project never reach the editor or the assistant of another.
"""
import io
import json
import os
import sys

from .core import EDITOR_EVENTS_ENV

PROJECTS_ENV = "SIREN_VSCODE_PROJECTS"


def _key(path):
    return os.path.normcase(os.path.realpath(path))


def events_for(folder):
    """The events file of the innermost known project that holds `folder`, or None."""
    try:
        with io.open(os.environ[PROJECTS_ENV], encoding="utf-8") as f:
            projects = json.load(f)
        folder = _key(folder)
        roots = [(_key(root), events) for root, events in projects.items()]
        inside = [(len(root), events) for root, events in roots
                  if folder == root or folder.startswith(root.rstrip(os.sep) + os.sep)]
        return max(inside)[1] if inside else None
    except (KeyError, IOError, OSError, ValueError, AttributeError):
        return None


def choose_events(folders=None):
    """Point this process at the events file of its project."""
    if folders is None:
        if os.environ.get(EDITOR_EVENTS_ENV):
            return  # a terminal of VS Code already says it
        try:
            folders = [os.getcwd(), sys.prefix]
        except OSError:  # the current folder is gone
            folders = [sys.prefix]
    for folder in folders:
        events = events_for(folder)
        if events:
            os.environ[EDITOR_EVENTS_ENV] = str(events) if sys.version_info[0] >= 3 else events.encode("utf-8")
            return
