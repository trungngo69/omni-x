#!/usr/bin/env python3
"""Generate a tools index that cannot drift from the repository tree.

The index is generated from two inputs that must agree exactly:

* a known tree (one repository path per line, e.g. ``git ls-tree``
  output), from which every ``tools/<name>/`` directory is derived, and
* an entries file describing each tool.

Generation refuses when the two disagree in either direction: an entry
pointing at a directory that is not in the tree (a dead link), or a
tool directory in the tree with no entry (a silent omission). Every
indexed tool must also have a ``README.md`` in the known tree, so the
index never links to an undocumented directory.

Added 2026-12-30. Written from scratch for OMNI X; see README.md for
sources. Standard library only.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass
from datetime import date
from pathlib import Path

CATEGORIES = ("onchain", "campaign", "content", "reporting")
CATEGORY_TITLES = {
    "onchain": "On-chain checks",
    "campaign": "Campaign operations",
    "content": "Content quality",
    "reporting": "Reporting and indexes",
}
NAME_RE = re.compile(r"^[a-z][a-z0-9]*(-[a-z0-9]+)*$")
PLACEHOLDER_RE = re.compile(
    r"\b(todo|tbd|fixme|lorem ipsum|placeholder|coming soon)\b", re.IGNORECASE
)
LINK_RE = re.compile(r"\[[^\]]*\]\([^)]*\)")
INDEX_LINK_RE = re.compile(r"\]\(([^)]+)\)")
ALLOWED_FIELDS = {"name", "summary", "category", "added"}
MIN_SUMMARY = 20
MAX_SUMMARY = 200


class IndexRefusal(Exception):
    """A refusal with a stable machine-readable code."""

    def __init__(self, code: str, detail: str):
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.detail = detail


@dataclass(frozen=True)
class Entry:
    name: str
    summary: str
    category: str
    added: date


def tools_from_tree(paths: list[str]) -> dict[str, bool]:
    """Map tool name -> whether its README.md is in the known tree."""
    tools: dict[str, bool] = {}
    for raw in paths:
        path = raw.strip()
        if not path:
            continue
        parts = path.split("/")
        if len(parts) < 2 or parts[0] != "tools":
            continue
        name = parts[1]
        if not NAME_RE.match(name):
            continue
        has_readme = tools.get(name, False)
        if len(parts) == 3 and parts[2] == "README.md":
            has_readme = True
        tools[name] = has_readme
    if not tools:
        raise IndexRefusal("NO_TOOLS", "known tree contains no tools/ directories")
    return tools


def parse_entry(raw: object, today: date) -> Entry:
    if not isinstance(raw, dict):
        raise IndexRefusal("INVALID_ENTRY", f"entry is not an object: {raw!r}")
    unknown = set(raw) - ALLOWED_FIELDS
    if unknown:
        raise IndexRefusal(
            "UNKNOWN_FIELD", f"unknown field(s) {sorted(unknown)} in {raw!r}"
        )
    missing = ALLOWED_FIELDS - set(raw)
    if missing:
        raise IndexRefusal(
            "MISSING_FIELD", f"missing field(s) {sorted(missing)} in {raw!r}"
        )
    name = raw["name"]
    if not isinstance(name, str) or not NAME_RE.match(name):
        raise IndexRefusal("INVALID_NAME", f"tool name is not kebab-case: {name!r}")
    category = raw["category"]
    if category not in CATEGORIES:
        raise IndexRefusal(
            "INVALID_CATEGORY",
            f"{name}: category {category!r} not in {list(CATEGORIES)}",
        )
    summary = raw["summary"]
    if not isinstance(summary, str) or not summary.strip():
        raise IndexRefusal("INVALID_SUMMARY", f"{name}: summary is empty")
    summary = " ".join(summary.split())
    if len(summary) < MIN_SUMMARY:
        raise IndexRefusal(
            "SUMMARY_TOO_SHORT",
            f"{name}: summary under {MIN_SUMMARY} characters says nothing",
        )
    if len(summary) > MAX_SUMMARY:
        raise IndexRefusal(
            "SUMMARY_TOO_LONG",
            f"{name}: summary over {MAX_SUMMARY} characters; link the README",
        )
    if PLACEHOLDER_RE.search(summary):
        raise IndexRefusal("PLACEHOLDER", f"{name}: summary is placeholder text")
    if LINK_RE.search(summary) or "](" in summary:
        raise IndexRefusal(
            "LINK_INJECTION", f"{name}: summary contains markdown link syntax"
        )
    try:
        added = date.fromisoformat(str(raw["added"]))
    except ValueError:
        raise IndexRefusal(
            "INVALID_DATE", f"{name}: added {raw['added']!r} is not YYYY-MM-DD"
        ) from None
    if added > today:
        raise IndexRefusal(
            "FUTURE_DATE", f"{name}: added {added} is after today {today}"
        )
    return Entry(name=name, summary=summary, category=category, added=added)


def validate(entries: list[Entry], tree_tools: dict[str, bool]) -> None:
    seen: set[str] = set()
    for entry in entries:
        if entry.name in seen:
            raise IndexRefusal("DUPLICATE_ENTRY", f"{entry.name} listed twice")
        seen.add(entry.name)
        if entry.name not in tree_tools:
            raise IndexRefusal(
                "UNKNOWN_TOOL",
                f"{entry.name} is not in the known tree; the link would be dead",
            )
        if not tree_tools[entry.name]:
            raise IndexRefusal(
                "README_MISSING",
                f"tools/{entry.name}/README.md is not in the known tree",
            )
    missing = sorted(set(tree_tools) - seen)
    if missing:
        raise IndexRefusal(
            "MISSING_TOOL",
            f"tool(s) in the tree with no index entry: {', '.join(missing)}",
        )


def relative_link(index_dir: str, tool_name: str) -> str:
    depth = len([p for p in index_dir.split("/") if p and p != "."])
    prefix = "../" * depth
    return f"{prefix}tools/{tool_name}/"


def render(entries: list[Entry], generated: date, index_dir: str = "docs") -> str:
    generator = (
        f"[tools-index]({relative_link(index_dir, 'tools-index')})"
        if any(e.name == "tools-index" for e in entries)
        else "tools-index"
    )
    lines = [
        "# Tools index",
        "",
        f"Generated {generated.isoformat()} by {generator} "
        f"from the known repository tree. {len(entries)} tools. "
        "An entry whose directory leaves the tree, or a tool directory "
        "with no entry, refuses generation instead of drifting.",
        "",
    ]
    for category in CATEGORIES:
        group = sorted(
            (e for e in entries if e.category == category), key=lambda e: e.name
        )
        if not group:
            continue
        lines += [f"## {CATEGORY_TITLES[category]}", ""]
        lines += ["| Tool | Added | What it does |", "| --- | --- | --- |"]
        for entry in group:
            summary = entry.summary.replace("|", "\\|")
            lines.append(
                f"| [{entry.name}]({relative_link(index_dir, entry.name)}) "
                f"| {entry.added.isoformat()} | {summary} |"
            )
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def check_index(text: str, tree_tools: dict[str, bool], index_dir: str = "docs") -> None:
    """Verify an existing index links exactly the tools in the tree."""
    linked: list[str] = []
    for target in INDEX_LINK_RE.findall(text):
        match = re.search(r"(?:^|/)tools/([a-z0-9-]+)/?$", target.strip())
        if match:
            linked.append(match.group(1))
    duplicates = sorted({n for n in linked if linked.count(n) > 1})
    # The header links tools-index itself; that one repeat is expected
    # only when tools-index also has its table row.
    duplicates = [n for n in duplicates if not (n == "tools-index" and linked.count(n) == 2)]
    if duplicates:
        raise IndexRefusal(
            "DUPLICATE_ENTRY", f"tool(s) linked more than once: {', '.join(duplicates)}"
        )
    unknown = sorted(set(linked) - set(tree_tools))
    if unknown:
        raise IndexRefusal(
            "UNKNOWN_TOOL", f"index links tool(s) not in the tree: {', '.join(unknown)}"
        )
    missing = sorted(set(tree_tools) - set(linked))
    if missing:
        raise IndexRefusal(
            "MISSING_TOOL", f"tool(s) in the tree not linked: {', '.join(missing)}"
        )


def load_entries(path: Path, today: date) -> list[Entry]:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise IndexRefusal("INVALID_ENTRIES", f"cannot read entries: {exc}") from None
    if not isinstance(raw, list) or not raw:
        raise IndexRefusal("INVALID_ENTRIES", "entries must be a non-empty JSON list")
    return [parse_entry(item, today) for item in raw]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--entries", type=Path, help="entries JSON file")
    parser.add_argument("--known-paths", type=Path, required=True,
                        help="known tree, one repository path per line")
    parser.add_argument("--out", type=Path, help="write the generated index here")
    parser.add_argument("--check", type=Path, help="check an existing index file")
    parser.add_argument("--index-dir", default="docs",
                        help="repository directory the index lives in (default docs)")
    parser.add_argument("--today", type=date.fromisoformat, default=date.today(),
                        help="reference date YYYY-MM-DD (default today)")
    args = parser.parse_args(argv)

    try:
        tree_tools = tools_from_tree(
            args.known_paths.read_text(encoding="utf-8").splitlines()
        )
        if args.check:
            check_index(
                args.check.read_text(encoding="utf-8"), tree_tools, args.index_dir
            )
            print(f"OK: {args.check} links exactly the {len(tree_tools)} tools in the tree")
            return 0
        if not args.entries:
            parser.error("--entries is required unless --check is used")
        entries = load_entries(args.entries, args.today)
        validate(entries, tree_tools)
        text = render(entries, args.today, args.index_dir)
        check_index(text, tree_tools, args.index_dir)  # self-check before writing
        if args.out:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(text, encoding="utf-8")
            print(f"OK: wrote {args.out} with {len(entries)} tools")
        else:
            sys.stdout.write(text)
        return 0
    except IndexRefusal as refusal:
        print(f"REFUSED {refusal.code}: {refusal.detail}", file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
