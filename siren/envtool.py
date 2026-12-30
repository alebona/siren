# -*- coding: utf-8 -*-
"""
Compare a .env file against its .env.example, catching drift.

Usage:
    siren-env diff
    siren-env diff --example .env.sample --env .env.local
"""
from __future__ import print_function

import argparse
import io
import re
import sys

from ._cli import banner
from ._output import safe_print


_KEY = re.compile(r"^\s*(?:export\s+)?([A-Za-z_][\w.-]*)\s*=\s*(.*)$")


def _closes(text, quote):
    return quote in re.sub(r"\\.", "", text)


def _parse_env_file(path):
    """The names of the keys. A value can take several lines, as private keys
    do: none of those lines may be taken for a key (see envFile.ts)."""
    keys = set()
    try:
        with io.open(path, "r", encoding="utf-8") as f:
            until = None  # what ends the value being skipped
            for line in f:
                line = line.strip()
                if until:
                    if until in line if len(until) > 1 else _closes(line, until):
                        until = None
                    continue
                match = _KEY.match(line)
                encoded = re.match(r"[A-Za-z0-9+/]{16,}={1,2}$", line) and line.upper() != line != line.lower()
                if not match or encoded:
                    continue
                keys.add(match.group(1))
                value = match.group(2)
                if value and value[0] in ("'", '"', "`") and not _closes(value[1:], value[0]):
                    until = value[0]
                elif "-----BEGIN" in value and "-----END" not in value:
                    until = "-----END"
    except (IOError, OSError):
        return None
    return keys


def diff(example_path, env_path):
    """
    Compare the keys of two env files.

    Returns a dict: {"missing_in_env": [...], "missing_in_example": [...]}
    or None for a file if it couldn't be read.
    """
    example_keys = _parse_env_file(example_path)
    env_keys = _parse_env_file(env_path)

    return {
        "example_keys": example_keys,
        "env_keys": env_keys,
        "missing_in_env": sorted(example_keys - env_keys) if example_keys is not None and env_keys is not None else [],
        "missing_in_example": sorted(env_keys - example_keys) if example_keys is not None and env_keys is not None else [],
    }


def main():
    parser = argparse.ArgumentParser(prog="siren-env")
    subparsers = parser.add_subparsers(dest="command")

    diff_parser = subparsers.add_parser("diff", help="Compare .env against .env.example")
    diff_parser.add_argument("--example", default=".env.example")
    diff_parser.add_argument("--env", default=".env")

    args = parser.parse_args()

    if args.command != "diff":
        parser.print_help()
        sys.exit(1)

    result = diff(args.example, args.env)

    if result["example_keys"] is None:
        safe_print(banner("ENV", "Error: could not read {}".format(args.example)))
        sys.exit(1)
    if result["env_keys"] is None:
        safe_print(banner("ENV", "Error: could not read {}".format(args.env)))
        sys.exit(1)

    if not result["missing_in_env"] and not result["missing_in_example"]:
        safe_print(banner("ENV", "{} and {} are in sync".format(args.example, args.env)))
        sys.exit(0)

    for key in result["missing_in_env"]:
        safe_print(banner("ENV", "[-] {} is in {} but missing from {}".format(key, args.example, args.env)))
    for key in result["missing_in_example"]:
        safe_print(banner("ENV", "[+] {} is in {} but missing from {}".format(key, args.env, args.example)))

    sys.exit(1)


if __name__ == "__main__":
    main()
