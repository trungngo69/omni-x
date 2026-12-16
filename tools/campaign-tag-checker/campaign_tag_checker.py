#!/usr/bin/env python3
"""Check a campaign draft contains every required handle, hashtag and link.

Campaign posts are usually scored by matching the required tags in the post
body. A missing or mistyped handle means the post may not count at all, and
the mistake is only visible after submission. This checker runs before
posting: give it the draft and the brief's required items, and it reports
exactly which ones are missing.

Matching rules:
- Handles (@name) and hashtags (#tag) match case-insensitively, but must
  appear as whole tokens: @ProjectX does not satisfy @Project, and
  #Build does not satisfy #BuildOn.
- Links must appear verbatim, except that a single trailing slash is
  ignored on either side (https://example.com/ matches https://example.com).

Exit codes: 0 = every required item present, 1 = something missing,
2 = invalid input. Add --json for machine-readable output.
"""

import argparse
import json
import re
import sys


def _token_present(text, prefix, name):
    pattern = r"(?<![\w" + re.escape(prefix) + r"])" + re.escape(prefix + name) + r"(?![\w])"
    return re.search(pattern, text, flags=re.IGNORECASE) is not None


def _link_present(text, link):
    candidates = {link, link.rstrip("/"), link.rstrip("/") + "/"}
    return any(candidate in text for candidate in candidates)


def check(draft, handles=(), hashtags=(), links=()):
    """Return {'ok': bool, 'missing': [...], 'present': [...]}."""
    missing, present = [], []
    for handle in handles:
        name = handle.lstrip("@")
        label = "@" + name
        (present if _token_present(draft, "@", name) else missing).append(label)
    for hashtag in hashtags:
        name = hashtag.lstrip("#")
        label = "#" + name
        (present if _token_present(draft, "#", name) else missing).append(label)
    for link in links:
        (present if _link_present(draft, link) else missing).append(link)
    return {"ok": not missing, "missing": missing, "present": present}


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Verify a campaign draft contains every required tag.")
    parser.add_argument("draft", help="path to the draft text file, or - for stdin")
    parser.add_argument("--handle", action="append", default=[],
                        help="required @handle (repeatable)")
    parser.add_argument("--hashtag", action="append", default=[],
                        help="required #hashtag (repeatable)")
    parser.add_argument("--link", action="append", default=[],
                        help="required link (repeatable)")
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    args = parser.parse_args(argv)

    if not (args.handle or args.hashtag or args.link):
        print("error: give at least one --handle, --hashtag or --link",
              file=sys.stderr)
        return 2
    try:
        draft = sys.stdin.read() if args.draft == "-" else open(
            args.draft, encoding="utf-8").read()
    except OSError as exc:
        print(f"error: cannot read draft: {exc}", file=sys.stderr)
        return 2

    result = check(draft, args.handle, args.hashtag, args.link)
    if args.json:
        print(json.dumps(result))
    elif result["ok"]:
        print(f"ok: all {len(result['present'])} required item(s) present")
    else:
        print("missing from draft:")
        for item in result["missing"]:
            print(f"- {item}")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
