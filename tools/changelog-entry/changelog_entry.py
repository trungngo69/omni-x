#!/usr/bin/env python3
"""Generate and insert one dated changelog entry with a source link.

A changelog entry is a claim: something changed, on a date, and here is
the evidence. This tool keeps that claim honest and consistently shaped:

- the date is a real ISO calendar date and never in the future;
- the category is one of the six conventional changelog groups
  (Added, Changed, Deprecated, Removed, Fixed, Security);
- the summary is one line and cannot smuggle in its own Markdown link;
- the source is a specific https page, not a homepage, a placeholder
  host, or a URL carrying credentials;
- inserting into an existing changelog keeps date sections newest
  first and categories in canonical order, and refuses an entry that
  is already recorded.

Original implementation for OMNI X, 2026-12-28. The six category names
and the ISO-date, newest-first convention follow Keep a Changelog
1.1.0 (https://keepachangelog.com/en/1.1.0/, accessed 2026-12-28);
no code or text was copied from it.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
import tempfile
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

CATEGORIES = ("Added", "Changed", "Deprecated", "Removed", "Fixed", "Security")
MAX_SUMMARY_CHARS = 240

_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_DATE_HEADING_RE = re.compile(r"^## (\d{4}-\d{2}-\d{2})\s*$")
_PLACEHOLDER_HOSTS = {"example.com", "example.net", "example.org", "localhost"}
_PLACEHOLDER_SUFFIXES = (".example", ".invalid", ".test", ".localhost")


class ChangelogError(ValueError):
    """Refusal with a stable machine-readable code."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass(frozen=True)
class Entry:
    day: date
    category: str
    summary: str
    source_url: str

    @property
    def bullet(self) -> str:
        return f"- {self.summary} ([source]({self.source_url}))"

    @property
    def block(self) -> str:
        return f"## {self.day.isoformat()}\n\n### {self.category}\n\n{self.bullet}\n"


def _parse_day(value, *, field: str) -> date:
    if isinstance(value, date):
        return value
    if not isinstance(value, str) or not _DATE_RE.match(value.strip()):
        raise ChangelogError(
            "INVALID_DATE", f"{field} must be an ISO date (YYYY-MM-DD), got {value!r}"
        )
    try:
        return date.fromisoformat(value.strip())
    except ValueError:
        raise ChangelogError(
            "INVALID_DATE", f"{field} is not a real calendar date: {value!r}"
        ) from None


def normalize_category(value) -> str:
    if isinstance(value, str):
        for category in CATEGORIES:
            if value.strip().casefold() == category.casefold():
                return category
    raise ChangelogError(
        "INVALID_CATEGORY",
        f"category must be one of {', '.join(CATEGORIES)}, got {value!r}",
    )


def normalize_summary(value) -> str:
    if not isinstance(value, str):
        raise ChangelogError("EMPTY_SUMMARY", "summary must be text")
    if any(ord(ch) < 32 and ch not in "\t\n\r" for ch in value):
        raise ChangelogError("INVALID_SUMMARY", "summary contains control characters")
    summary = " ".join(value.split())
    if not summary:
        raise ChangelogError("EMPTY_SUMMARY", "summary is empty")
    if "[" in summary or "]" in summary:
        raise ChangelogError(
            "INVALID_SUMMARY",
            "summary may not contain '[' or ']': the only link in an entry "
            "is the checked source link",
        )
    if len(summary) > MAX_SUMMARY_CHARS:
        raise ChangelogError(
            "SUMMARY_TOO_LONG",
            f"summary is {len(summary)} chars; keep it to {MAX_SUMMARY_CHARS} "
            "so the entry stays scannable",
        )
    if summary[-1] not in ".!?":
        summary += "."
    return summary


def validate_source_url(value) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ChangelogError("INVALID_SOURCE_URL", "a source URL is required")
    url = value.strip()
    if any(ch.isspace() or ord(ch) < 32 for ch in url):
        raise ChangelogError("INVALID_SOURCE_URL", "source URL contains whitespace")
    if any(ch in url for ch in '()[]<>"'):
        raise ChangelogError(
            "INVALID_SOURCE_URL",
            "source URL contains characters that would break the Markdown link",
        )
    parsed = urlparse(url)
    if parsed.scheme != "https":
        raise ChangelogError(
            "INVALID_SOURCE_URL", f"source URL must be https, got scheme {parsed.scheme!r}"
        )
    if parsed.username or parsed.password:
        raise ChangelogError(
            "INVALID_SOURCE_URL", "source URL must not carry credentials"
        )
    host = (parsed.hostname or "").lower()
    if not host or "." not in host:
        raise ChangelogError("INVALID_SOURCE_URL", "source URL has no public host")
    try:
        parsed.port
    except ValueError:
        raise ChangelogError("INVALID_SOURCE_URL", "source URL has an invalid port") from None
    if host in _PLACEHOLDER_HOSTS or host.endswith(_PLACEHOLDER_SUFFIXES) or any(
        host.endswith("." + h) for h in _PLACEHOLDER_HOSTS
    ):
        raise ChangelogError(
            "PLACEHOLDER_SOURCE", f"source URL host {host!r} is a placeholder"
        )
    if parsed.path in ("", "/") and not parsed.query and not parsed.fragment:
        raise ChangelogError(
            "SOURCE_TOO_GENERAL",
            "source URL is a homepage; link the specific page that "
            "evidences the change",
        )
    return url


def make_entry(day, category, summary, source_url, *, today=None) -> Entry:
    entry_day = _parse_day(day, field="date")
    reference = _parse_day(today, field="today") if today is not None else date.today()
    if entry_day > reference:
        raise ChangelogError(
            "FUTURE_DATE",
            f"entry date {entry_day.isoformat()} is after today "
            f"{reference.isoformat()}; a changelog records what happened, "
            "not what is planned",
        )
    return Entry(
        day=entry_day,
        category=normalize_category(category),
        summary=normalize_summary(summary),
        source_url=validate_source_url(source_url),
    )


def _check_duplicate(text: str, entry: Entry) -> None:
    wanted_summary = entry.summary.casefold()
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped.startswith("- "):
            continue
        body = stripped[2:]
        match = re.match(r"^(.*) \(\[source\]\(([^)]+)\)\)$", body)
        if match:
            existing_summary, existing_url = match.group(1), match.group(2)
            if (
                existing_summary.casefold() == wanted_summary
                and existing_url == entry.source_url
            ):
                raise ChangelogError(
                    "DUPLICATE_ENTRY",
                    "an entry with this summary and source is already recorded",
                )
        elif body.casefold() == wanted_summary:
            raise ChangelogError(
                "DUPLICATE_ENTRY", "an entry with this summary is already recorded"
            )


def _split_blocks(text: str):
    """Split into (preamble, [(heading_line, body), ...]) on '## ' headings."""
    preamble_lines: list[str] = []
    blocks: list[list] = []
    current = None
    for line in text.split("\n"):
        if line.startswith("## "):
            current = [line.rstrip(), []]
            blocks.append(current)
        elif current is None:
            preamble_lines.append(line)
        else:
            current[1].append(line)
    return "\n".join(preamble_lines).strip(), [
        (heading, "\n".join(body).strip()) for heading, body in blocks
    ]


def _insert_into_date_block(body: str, entry: Entry) -> str:
    intro_lines: list[str] = []
    subsections: list[list] = []
    current = None
    for line in body.split("\n") if body else []:
        if line.startswith("### "):
            current = [line.rstrip(), []]
            subsections.append(current)
        elif current is None:
            intro_lines.append(line)
        else:
            current[1].append(line)
    intro = "\n".join(intro_lines).strip()
    subs = [(h, "\n".join(b).strip()) for h, b in subsections]

    for index, (heading, sub_body) in enumerate(subs):
        if heading == f"### {entry.category}":
            merged = f"{sub_body}\n{entry.bullet}" if sub_body else entry.bullet
            subs[index] = (heading, merged)
            break
    else:
        new_sub = (f"### {entry.category}", entry.bullet)
        order = CATEGORIES.index(entry.category)
        position = len(subs)
        for index, (heading, _) in enumerate(subs):
            name = heading[4:].strip()
            if name in CATEGORIES and CATEGORIES.index(name) > order:
                position = index
                break
        subs.insert(position, new_sub)

    parts = [intro] if intro else []
    parts += [f"{heading}\n\n{sub_body}" if sub_body else heading for heading, sub_body in subs]
    return "\n\n".join(parts)


def insert_entry(text: str, entry: Entry) -> str:
    """Return `text` with `entry` inserted, date sections newest first.

    Blank lines between top-level sections are normalized to one; the
    content of existing sections is otherwise preserved. CRLF input is
    normalized to LF.
    """
    if not isinstance(text, str):
        raise ChangelogError("INVALID_CHANGELOG", "changelog text must be a string")
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    _check_duplicate(normalized, entry)
    preamble, blocks = _split_blocks(normalized)

    date_positions: list[tuple[int, date]] = []
    seen_days: set[date] = set()
    for index, (heading, _) in enumerate(blocks):
        match = _DATE_HEADING_RE.match(heading)
        if match:
            day = _parse_day(match.group(1), field="changelog heading date")
            if day in seen_days:
                raise ChangelogError(
                    "MALFORMED_CHANGELOG",
                    f"duplicate date section {day.isoformat()}; merge it by hand first",
                )
            seen_days.add(day)
            date_positions.append((index, day))

    for index, day in date_positions:
        if day == entry.day:
            heading, body = blocks[index]
            blocks[index] = (heading, _insert_into_date_block(body, entry))
            break
    else:
        new_block = (
            f"## {entry.day.isoformat()}",
            f"### {entry.category}\n\n{entry.bullet}",
        )
        position = None
        for index, day in date_positions:
            if day < entry.day:
                position = index
                break
        if position is None:
            position = date_positions[-1][0] + 1 if date_positions else len(blocks)
        blocks.insert(position, new_block)

    parts = [preamble] if preamble else []
    parts += [f"{heading}\n\n{body}" if body else heading for heading, body in blocks]
    return "\n\n".join(parts) + "\n"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Generate or insert a dated changelog entry with a source link."
    )
    parser.add_argument("--date", default=date.today().isoformat(),
                        help="entry date, YYYY-MM-DD (default: today)")
    parser.add_argument("--today", default=None,
                        help="reference 'today' for the future-date check")
    parser.add_argument("--category", required=True,
                        help="one of: " + ", ".join(CATEGORIES))
    parser.add_argument("--summary", required=True, help="one-line summary")
    parser.add_argument("--source", required=True, help="specific https source URL")
    parser.add_argument("--file", default=None,
                        help="changelog file to insert into (default: print only)")
    parser.add_argument("--create", action="store_true",
                        help="create --file with a title if it does not exist")
    parser.add_argument("--dry-run", action="store_true",
                        help="print the resulting changelog instead of writing")
    args = parser.parse_args(argv)

    try:
        entry = make_entry(args.date, args.category, args.summary, args.source,
                           today=args.today)
        if args.file is None:
            sys.stdout.write(entry.block)
            return 0
        path = Path(args.file)
        if path.exists():
            text = path.read_text(encoding="utf-8")
        elif args.create:
            text = "# Changelog\n"
        else:
            raise ChangelogError(
                "FILE_NOT_FOUND", f"{args.file} does not exist (use --create to start it)"
            )
        result = insert_entry(text, entry)
        if args.dry_run:
            sys.stdout.write(result)
            return 0
        fd, tmp_name = tempfile.mkstemp(dir=str(path.parent), suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                handle.write(result)
            os.replace(tmp_name, path)
        except BaseException:
            if os.path.exists(tmp_name):
                os.unlink(tmp_name)
            raise
        print(f"inserted {entry.day.isoformat()} {entry.category} entry into {args.file}")
        return 0
    except ChangelogError as error:
        print(f"ERROR {error.code}: {error.message}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
