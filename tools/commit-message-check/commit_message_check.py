#!/usr/bin/env python3
"""Check a commit message before it is pushed.

House rules on top of the Conventional Commits shape
``<type>[optional scope][!]: <description>``:

- subject at most 72 characters, description at least 8, lowercase
  start, no trailing period, no placeholder or content-free wording;
- a blank line between subject and body, body lines at most 100
  characters (URLs exempt, they cannot be wrapped);
- a ``!`` breaking marker must be explained by a ``BREAKING CHANGE:``
  footer, so the break is never announced without saying what broke;
- no secret material and no full wallet address anywhere in the
  message. A commit message is public forever and cannot be edited
  away, so the scan runs over subject, body and footers alike.

Every refusal carries a stable code. The checker reports all problems
it finds, not just the first, so one pass fixes the whole message.

Added 2026-12-31. The type/scope/description shape follows the
Conventional Commits 1.0.0 specification
(https://www.conventionalcommits.org/en/v1.0.0/, CC BY 3.0, checked
2026-12-31); the length caps, wording rules and secret/wallet scan
are OMNI X house rules. No code or text was copied from the spec.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field

ALLOWED_TYPES = (
    "feat", "fix", "docs", "style", "refactor", "perf", "test",
    "build", "ci", "chore", "revert",
)
SUBJECT_MAX = 72
DESCRIPTION_MIN = 8
BODY_LINE_MAX = 100

SUBJECT_RE = re.compile(
    r"^(?P<type>[a-z]+)(?:\((?P<scope>[^()]*)\))?(?P<bang>!)?:(?P<rest>.*)$"
)
SCOPE_RE = re.compile(r"^[a-z0-9]+(?:[._/-][a-z0-9]+)*$")
PLACEHOLDER_RE = re.compile(
    r"\b(todo|wip|tbd|xxx|lorem|placeholder|fixme)\b", re.IGNORECASE
)
# Descriptions that say nothing even though they parse.
VAGUE_DESCRIPTIONS = {
    "update", "updates", "fix", "fixes", "change", "changes",
    "misc", "stuff", "various", "improvements", "cleanup",
    "update code", "fix bug", "fix bugs", "minor fixes",
    "small changes", "work in progress",
}

# Secret material. Patterns are deliberately specific (provider token
# shapes, labelled assignments, 64-hex keys) so ordinary prose and
# short commit SHAs do not trip them.
SECRET_PATTERNS = (
    ("private key (64 hex)", re.compile(r"\b(?:0x)?[0-9a-fA-F]{64}\b")),
    ("GitHub token", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}\b")),
    ("GitHub fine-grained token", re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b")),
    ("OpenAI-style key", re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9_-]{20,}\b")),
    ("AWS access key id", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("Slack token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b")),
    ("bearer token", re.compile(r"\bBearer\s+[A-Za-z0-9._~+/=-]{16,}", re.IGNORECASE)),
    ("labelled secret", re.compile(
        r"\b(?:password|passwd|api[_-]?key|secret|mnemonic|seed[_ ]?phrase|"
        r"private[_ ]?key)\s*[:=]\s*\S+",
        re.IGNORECASE,
    )),
    ("PEM block", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
)
WALLET_RE = re.compile(r"\b0x[0-9a-fA-F]{40}\b")


@dataclass
class Problem:
    code: str
    detail: str


@dataclass
class Report:
    ok: bool
    type: str | None = None
    scope: str | None = None
    breaking: bool = False
    description: str | None = None
    problems: list[Problem] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "ok": self.ok,
            "type": self.type,
            "scope": self.scope,
            "breaking": self.breaking,
            "description": self.description,
            "problems": [
                {"code": p.code, "detail": p.detail} for p in self.problems
            ],
        }


def check_message(message: str, *, allow_merge: bool = False) -> Report:
    problems: list[Problem] = []

    def refuse(code: str, detail: str) -> None:
        problems.append(Problem(code, detail))

    if not message.strip():
        return Report(False, problems=[Problem("EMPTY_MESSAGE", "message is empty")])

    # Secret/wallet scan first and over everything: even a message that
    # also fails the shape rules must surface the leak.
    for label, pattern in SECRET_PATTERNS:
        if pattern.search(message):
            refuse("SECRET_DETECTED", f"message appears to contain a {label}")
    if WALLET_RE.search(message):
        refuse(
            "WALLET_ADDRESS",
            "message contains a full 0x wallet/contract address; "
            "commit messages are public and permanent",
        )

    lines = message.rstrip("\n").split("\n")
    subject = lines[0]

    if subject.startswith("Merge "):
        if not allow_merge:
            refuse(
                "MERGE_SUBJECT",
                "merge subjects are refused unless --allow-merge is given",
            )
        # Merge subjects skip the shape rules either way; the secret
        # and wallet scan above has already run.
        return Report(not problems, description=subject, problems=problems)
    if subject != subject.strip():
        refuse("SUBJECT_WHITESPACE", "subject has leading or trailing whitespace")
        subject = subject.strip()
    if len(subject) > SUBJECT_MAX:
        refuse(
            "SUBJECT_TOO_LONG",
            f"subject is {len(subject)} characters, cap is {SUBJECT_MAX}",
        )

    match = SUBJECT_RE.match(subject)
    type_ = scope = description = None
    breaking = False
    if match is None:
        refuse(
            "MISSING_TYPE",
            "subject must start with <type>[scope][!]: <description>",
        )
    else:
        type_ = match.group("type")
        scope = match.group("scope")
        breaking = bool(match.group("bang"))
        rest = match.group("rest")
        if type_ not in ALLOWED_TYPES:
            refuse(
                "UNKNOWN_TYPE",
                f"type {type_!r} is not one of {', '.join(ALLOWED_TYPES)}",
            )
        if scope is not None and not SCOPE_RE.match(scope):
            refuse(
                "INVALID_SCOPE",
                f"scope {scope!r} must be lowercase words joined by . _ / or -",
            )
        if not rest.startswith(" ") or rest.startswith("  "):
            refuse(
                "MISSING_SPACE_AFTER_COLON",
                "exactly one space must follow the colon",
            )
            description = rest.strip()
        else:
            description = rest[1:]
        if description is not None:
            if len(description) < DESCRIPTION_MIN:
                refuse(
                    "DESCRIPTION_TOO_SHORT",
                    f"description is {len(description)} characters, "
                    f"minimum is {DESCRIPTION_MIN}",
                )
            if description[:1].isupper():
                refuse(
                    "DESCRIPTION_CAPITALIZED",
                    "description must start lowercase (house style)",
                )
            if description.endswith("."):
                refuse(
                    "DESCRIPTION_TRAILING_PERIOD",
                    "description must not end with a period",
                )
            if PLACEHOLDER_RE.search(description):
                refuse("PLACEHOLDER", "description contains placeholder wording")
            if description.strip().lower() in VAGUE_DESCRIPTIONS:
                refuse(
                    "VAGUE_DESCRIPTION",
                    f"description {description.strip()!r} says nothing; "
                    "name what changed",
                )

    body = lines[1:]
    if body:
        if body[0].strip():
            refuse(
                "MISSING_BLANK_LINE",
                "a blank line must separate the subject from the body",
            )
        for i, line in enumerate(body, start=2):
            if len(line) > BODY_LINE_MAX and "://" not in line:
                refuse(
                    "BODY_LINE_TOO_LONG",
                    f"line {i} is {len(line)} characters, cap is {BODY_LINE_MAX}",
                )
                break

    has_breaking_footer = any(
        line.startswith("BREAKING CHANGE: ") and len(line) > len("BREAKING CHANGE: ")
        for line in body
    )
    if breaking and not has_breaking_footer:
        refuse(
            "BREAKING_FOOTER_MISSING",
            "'!' announces a breaking change but no 'BREAKING CHANGE: ...' "
            "footer explains what broke",
        )
    if has_breaking_footer:
        breaking = True

    return Report(
        ok=not problems,
        type=type_,
        scope=scope,
        breaking=breaking,
        description=description,
        problems=problems,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Check a commit message before pushing."
    )
    parser.add_argument(
        "file", nargs="?",
        help="file containing the message (default: stdin; '-' also stdin)",
    )
    parser.add_argument("-m", "--message", help="message text instead of a file")
    parser.add_argument("--allow-merge", action="store_true",
                        help="accept auto-generated merge subjects")
    parser.add_argument("--json", action="store_true", help="print JSON report")
    args = parser.parse_args(argv)

    if args.message is not None:
        message = args.message
    elif args.file and args.file != "-":
        with open(args.file, encoding="utf-8") as fh:
            message = fh.read()
    else:
        message = sys.stdin.read()

    report = check_message(message, allow_merge=args.allow_merge)
    if args.json:
        print(json.dumps(report.to_dict(), indent=2))
    elif report.ok:
        print(f"OK {report.type}"
              + (f"({report.scope})" if report.scope else "")
              + ("!" if report.breaking else "")
              + f": {report.description}")
    else:
        for problem in report.problems:
            print(f"REFUSED {problem.code}: {problem.detail}")
    return 0 if report.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
