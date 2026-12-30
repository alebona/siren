# -*- coding: utf-8 -*-
"""
siren.report() and siren.profile() sent data to an online service that is
closed. The names stay, doing nothing, so code that still has them runs.
"""
from __future__ import print_function

import functools

from ._cli import banner
from ._output import safe_print

_warned = set()


def _warn(name):
    if name not in _warned:
        _warned.add(name)
        safe_print(banner("INFO", "siren.{}() no longer does anything: its online service is closed. You can remove it.".format(name)))


def report(exc=None, label=None):
    _warn("report")


def profile(func=None, **options):
    if func is None:
        return functools.partial(profile, **options)
    _warn("profile")
    return func


class profile_block(object):
    def __init__(self, name, label=None):
        _warn("profile_block")

    def __enter__(self):
        return self

    def __exit__(self, *error):
        return False


def perf_flush():
    pass
