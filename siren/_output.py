# -*- coding: utf-8 -*-
import io
import os
import sys


def safe_print(text):
    try:
        print(text)
    except UnicodeEncodeError:
        encoding = getattr(sys.stdout, "encoding", None) or "ascii"
        print(text.encode(encoding, errors="replace").decode(encoding, errors="replace"))


def private_dir(path):
    """`path`, created if needed, open only to the user."""
    if not os.path.isdir(path):
        os.makedirs(path, 0o700)
    return path


def write_private(path, text):
    """Write a file that only the user can read (on Windows, the home folder already is)."""
    if isinstance(text, bytes):  # Python 2
        text = text.decode("utf-8")
    with io.open(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
        f.write(text)
    os.chmod(path, 0o600)


def checked_name(name):
    """A name that becomes a file name: never a path to somewhere else."""
    separators = "/\\:" if os.name == "nt" else "/"
    if not name or any(c in separators for c in name):
        raise ValueError(u"Not a valid name: {}".format(name))
    return name
