#!/usr/bin/env python3
"""Validate an X angle-coverage log before claiming a topic is unused.

Search alone is not evidence: X search does not reliably surface long-form
Articles, so an empty ``from:<handle> <keyword>`` result can hide existing
posts. A log may only conclude ``unused`` after the Articles tab and the
profile timeline were both checked and neither turned up a matching post.

Original OMNI X code, 2026-12-17. No external code or text reused.
"""
import argparse
import json
import sys
from datetime import date

CONCLUSIONS = ("unused", "used", "inconclusive")
REQUIRED_SURFACES = ("articles_tab", "profile_timeline")


def validate(log):
    """Return a list of error strings; empty means the log is sound."""
    errors = []
    if not isinstance(log, dict):
        return ["log must be a JSON object"]

    account = log.get("account", "")
    if not isinstance(account, str) or not account.startswith("@") or len(account) < 2:
        errors.append("account must be a handle like @example")
    if not str(log.get("topic", "")).strip():
        errors.append("topic must not be empty")
    try:
        date.fromisoformat(str(log.get("checked_at", "")))
    except ValueError:
        errors.append("checked_at must be an ISO date, e.g. 2026-12-17")

    conclusion = log.get("conclusion")
    if conclusion not in CONCLUSIONS:
        errors.append(f"conclusion must be one of {', '.join(CONCLUSIONS)}")

    surfaces = log.get("surfaces")
    if not isinstance(surfaces, dict):
        errors.append("surfaces must be an object")
        return errors

    found_anywhere = []
    for name, surface in surfaces.items():
        if not isinstance(surface, dict):
            errors.append(f"surfaces.{name} must be an object")
            continue
        found = surface.get("found", [])
        if not isinstance(found, list):
            errors.append(f"surfaces.{name}.found must be a list")
        elif found:
            found_anywhere.append(name)

    if conclusion == "unused":
        for name in REQUIRED_SURFACES:
            surface = surfaces.get(name)
            if not isinstance(surface, dict) or surface.get("checked") is not True:
                errors.append(
                    f"cannot conclude unused: {name} was not checked "
                    "(search alone does not surface Articles)"
                )
        if found_anywhere:
            errors.append(
                "cannot conclude unused: matching posts found on "
                + ", ".join(sorted(found_anywhere))
            )
    if conclusion == "used" and not found_anywhere:
        errors.append("conclusion used needs at least one found post as evidence")
    return errors


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("log", help="angle-log JSON file, or - for stdin")
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    args = parser.parse_args(argv)
    try:
        raw = sys.stdin.read() if args.log == "-" else open(args.log, encoding="utf-8").read()
        log = json.loads(raw)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"invalid input: {exc}", file=sys.stderr)
        return 2
    errors = validate(log)
    if args.json:
        print(json.dumps({"ok": not errors, "errors": errors}))
    elif errors:
        print("coverage log is not sound:")
        for error in errors:
            print(f"- {error}")
    else:
        print(f"ok: {log['account']} / {log['topic']} -> {log['conclusion']}")
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
