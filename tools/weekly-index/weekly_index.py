#!/usr/bin/env python3
"""Generate a weekly index of shipped items, with dead-link refusal.

Added 2026-12-29 for OMNI X.

A weekly index is only worth reading if every line really shipped that
week and every link still resolves. This tool therefore refuses --
with a stable code, never a guess -- entries that are future-dated,
outside the ISO week, duplicated, placeholder, or pointing at a
repository path that is not in the known tree / on disk. External
https links are refused on placeholder hosts, and can be checked
through an injected status checker (``--check-urls`` on the CLI).

Entries are JSON objects::

    {"date": "2026-12-27", "title": "holder-concentration",
     "path": "tools/holder-concentration",
     "summary": "Top-N share, HHI, Gini and Nakamoto coefficient."}

Exactly one of ``path`` (repository-relative) or ``url`` (https) is
required. Weeks are ISO weeks: Monday to Sunday, labelled with
``date.isocalendar()`` semantics from the Python standard library.
"""

from __future__ import annotations

import argparse
import json
import posixpath
import re
import sys
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import urlparse

PLACEHOLDER_HOSTS = {"example.com", "example.org", "example.net", "localhost"}
PLACEHOLDER_WORDS = ("todo", "tbd", "placeholder", "lorem ipsum", "xxx")
_LINK_INJECTION = re.compile(r"[\[\]()\n\r]")
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_MD_LINK_RE = re.compile(r"\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")


class Refusal(ValueError):
    """A validation refusal carrying a stable machine-readable code."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(f"{code}: {message}")
        self.code = code


@dataclass(frozen=True)
class Entry:
    day: date
    title: str
    summary: str
    path: str | None = None
    url: str | None = None

    @property
    def target(self) -> str:
        return self.path or self.url or ""


def week_bounds(day: date) -> tuple[date, date]:
    """Return (Monday, Sunday) of the ISO week containing ``day``."""
    monday = day - timedelta(days=day.weekday())
    return monday, monday + timedelta(days=6)


def week_label(day: date) -> str:
    iso = day.isocalendar()
    return f"{iso.year}-W{iso.week:02d}"


def _parse_date(value: object, field: str) -> date:
    if not isinstance(value, str) or not _DATE_RE.match(value):
        raise Refusal("INVALID_DATE", f"{field} must be YYYY-MM-DD, got {value!r}")
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise Refusal("INVALID_DATE", f"{field} is not a real date: {value}") from None


def _clean_text(value: object, field: str, *, required: bool) -> str:
    if value is None and not required:
        return ""
    if not isinstance(value, str) or not value.strip():
        raise Refusal("MISSING_FIELD", f"{field} is required and must be non-empty")
    text = value.strip()
    if _LINK_INJECTION.search(text):
        raise Refusal("LINK_INJECTION", f"{field} contains markdown link syntax")
    lowered = text.lower()
    if any(word in lowered for word in PLACEHOLDER_WORDS):
        raise Refusal("PLACEHOLDER", f"{field} looks like a placeholder: {text!r}")
    return text


def _validate_path(value: object) -> str:
    if not isinstance(value, str) or not value.strip():
        raise Refusal("MISSING_FIELD", "path must be a non-empty string")
    path = value.strip().rstrip("/")
    if (
        path.startswith("/")
        or not path
        or "\\" in path
        or "://" in path
        or any(part in ("", ".", "..") for part in path.split("/"))
    ):
        raise Refusal("INVALID_PATH", f"path must be clean and repository-relative: {value!r}")
    return path


def _validate_url(value: object) -> str:
    if not isinstance(value, str) or not value.strip():
        raise Refusal("MISSING_FIELD", "url must be a non-empty string")
    url = value.strip()
    parsed = urlparse(url)
    if parsed.scheme != "https" or not parsed.netloc:
        raise Refusal("INVALID_URL", f"url must be an https URL: {value!r}")
    if parsed.username or parsed.password:
        raise Refusal("CREDENTIAL_IN_URL", "url must not embed credentials")
    if parsed.hostname in PLACEHOLDER_HOSTS:
        raise Refusal("PLACEHOLDER", f"url host is a placeholder: {parsed.hostname}")
    if any(ch.isspace() for ch in url):
        raise Refusal("INVALID_URL", "url must not contain whitespace")
    return url


def _path_known(path: str, known_paths: set[str] | None, root: Path | None) -> bool:
    if known_paths is not None:
        return path in known_paths or any(
            known.startswith(path + "/") for known in known_paths
        )
    if root is not None:
        return (root / path).exists()
    return True  # no tree supplied: shape checked, existence unverified


def parse_entries(
    raw: object,
    *,
    week_of: date,
    today: date | None = None,
    known_paths: set[str] | None = None,
    root: Path | None = None,
    url_status=None,
) -> list[Entry]:
    """Validate raw JSON entries for the ISO week containing ``week_of``.

    ``url_status`` is an optional callable(url) -> int | None. When
    supplied, a 404/410 refuses as DEAD_LINK and an unknown status
    refuses as LINK_UNVERIFIED: a checked index must not claim a link
    works when the check itself failed.
    """
    if not isinstance(raw, list) or not raw:
        raise Refusal("EMPTY", "entries must be a non-empty JSON list")
    today = today or date.today()
    monday, sunday = week_bounds(week_of)
    entries: list[Entry] = []
    seen_titles: set[str] = set()
    seen_targets: set[str] = set()
    for i, item in enumerate(raw):
        if not isinstance(item, dict):
            raise Refusal("INVALID_ENTRY", f"entry {i} is not an object")
        unknown = set(item) - {"date", "title", "summary", "path", "url"}
        if unknown:
            raise Refusal("UNKNOWN_FIELD", f"entry {i} has unknown fields: {sorted(unknown)}")
        day = _parse_date(item.get("date"), f"entry {i} date")
        if day > today:
            raise Refusal("FUTURE_DATE", f"entry {i} is future-dated: {day}")
        if not monday <= day <= sunday:
            raise Refusal(
                "OUT_OF_WEEK",
                f"entry {i} date {day} is outside {week_label(week_of)} "
                f"({monday} to {sunday})",
            )
        title = _clean_text(item.get("title"), f"entry {i} title", required=True)
        summary = _clean_text(item.get("summary"), f"entry {i} summary", required=False)
        has_path, has_url = "path" in item, "url" in item
        if has_path == has_url:
            raise Refusal("TARGET_AMBIGUOUS", f"entry {i} needs exactly one of path/url")
        path = _validate_path(item["path"]) if has_path else None
        url = _validate_url(item["url"]) if has_url else None
        if path is not None and not _path_known(path, known_paths, root):
            raise Refusal("DEAD_LINK", f"entry {i} path not in known tree: {path}")
        if url is not None and url_status is not None:
            status = url_status(url)
            if status in (404, 410):
                raise Refusal("DEAD_LINK", f"entry {i} url returned {status}: {url}")
            if status is None or status >= 400:
                raise Refusal("LINK_UNVERIFIED", f"entry {i} url check gave {status}: {url}")
        title_key, target_key = title.lower(), (path or url or "").lower()
        if title_key in seen_titles or target_key in seen_targets:
            raise Refusal("DUPLICATE", f"entry {i} duplicates an earlier title or target")
        seen_titles.add(title_key)
        seen_targets.add(target_key)
        entries.append(Entry(day=day, title=title, summary=summary, path=path, url=url))
    return sorted(entries, key=lambda e: (e.day, e.title.lower()))


def render_index(entries: list[Entry], *, week_of: date, index_dir: str = "docs/weekly") -> str:
    """Render validated entries as a markdown weekly index."""
    if not entries:
        raise Refusal("EMPTY", "no entries to render")
    monday, sunday = week_bounds(week_of)
    lines = [
        f"# {week_label(week_of)}: {monday.isoformat()} to {sunday.isoformat()}",
        "",
        "| Date | Item | Summary |",
        "| --- | --- | --- |",
    ]
    for entry in entries:
        if entry.path is not None:
            href = posixpath.relpath(entry.path, index_dir or ".")
        else:
            href = entry.url or ""
        summary = entry.summary.replace("|", "\\|")
        lines.append(
            f"| {entry.day.isoformat()} | [{entry.title}]({href}) | {summary} |"
        )
    lines.append("")
    return "\n".join(lines)


def check_markdown_links(
    text: str,
    *,
    index_dir: str = "docs/weekly",
    known_paths: set[str] | None = None,
    root: Path | None = None,
    url_status=None,
) -> list[str]:
    """Return the checked link targets, refusing on any dead link."""
    targets = _MD_LINK_RE.findall(text)
    if not targets:
        raise Refusal("EMPTY", "no markdown links found to check")
    for target in targets:
        if target.startswith("#") or target.startswith("mailto:"):
            continue
        if target.startswith("https://"):
            _validate_url(target)
            if url_status is not None:
                status = url_status(target)
                if status in (404, 410):
                    raise Refusal("DEAD_LINK", f"{target} returned {status}")
                if status is None or status >= 400:
                    raise Refusal("LINK_UNVERIFIED", f"{target} check gave {status}")
            continue
        if "://" in target:
            raise Refusal("INVALID_URL", f"only https external links allowed: {target}")
        resolved = posixpath.normpath(posixpath.join(index_dir, target.split("#")[0]))
        if resolved.startswith("../") or resolved == "..":
            raise Refusal("INVALID_PATH", f"link escapes the repository: {target}")
        if not _path_known(resolved, known_paths, root):
            raise Refusal("DEAD_LINK", f"link target not in known tree: {target} -> {resolved}")
    return targets


def _http_status(url: str) -> int | None:
    request = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "weekly-index/1.0"})
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            return int(response.status)
    except urllib.error.HTTPError as exc:
        return int(exc.code)
    except OSError:
        return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--entries", help="JSON file with the entry list")
    parser.add_argument("--check", help="existing markdown index to link-check")
    parser.add_argument("--week-of", help="any date in the target ISO week, YYYY-MM-DD")
    parser.add_argument("--today", help="reference date for the future check, YYYY-MM-DD")
    parser.add_argument("--known-paths", help="file with one repository path per line")
    parser.add_argument("--root", help="repository root to check paths against")
    parser.add_argument("--index-dir", default="docs/weekly")
    parser.add_argument("--check-urls", action="store_true", help="HEAD-check https links")
    parser.add_argument("--out", help="write the index here instead of stdout")
    args = parser.parse_args(argv)
    try:
        known = None
        if args.known_paths:
            known = {
                line.strip().strip("/")
                for line in Path(args.known_paths).read_text(encoding="utf-8").splitlines()
                if line.strip() and not line.strip().startswith("#")
            }
        root = Path(args.root) if args.root else None
        url_status = _http_status if args.check_urls else None
        if args.check:
            targets = check_markdown_links(
                Path(args.check).read_text(encoding="utf-8"),
                index_dir=args.index_dir, known_paths=known, root=root,
                url_status=url_status,
            )
            print(f"OK: {len(targets)} links checked, none dead")
            return 0
        if not args.entries or not args.week_of:
            parser.error("--entries and --week-of are required unless --check is used")
        week_of = _parse_date(args.week_of, "--week-of")
        today = _parse_date(args.today, "--today") if args.today else None
        raw = json.loads(Path(args.entries).read_text(encoding="utf-8"))
        entries = parse_entries(
            raw, week_of=week_of, today=today, known_paths=known, root=root,
            url_status=url_status,
        )
        text = render_index(entries, week_of=week_of, index_dir=args.index_dir)
        # The generated index must pass its own link check before it ships.
        check_markdown_links(
            text, index_dir=args.index_dir, known_paths=known, root=root,
            url_status=url_status,
        )
        if args.out:
            out = Path(args.out)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(text, encoding="utf-8")
            print(f"wrote {out} ({len(entries)} entries)")
        else:
            sys.stdout.write(text)
        return 0
    except Refusal as exc:
        print(str(exc), file=sys.stderr)
        return 2
    except (OSError, json.JSONDecodeError) as exc:
        print(f"INPUT_ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
