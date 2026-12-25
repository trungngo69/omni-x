#!/usr/bin/env python3
"""Check that every bounty claim is tied to real, checkable evidence.

A submission pack is a list of claims. Each claim must carry the evidence
types its brief requires, and every evidence item must be something a
reviewer can open: a public https link, a real screenshot file, or an
on-chain transaction hash with its chain named.

The checker refuses the failure modes that get submissions rejected:
a claim with no evidence, a placeholder locator (TODO, example.com,
<your-link>), a rendered or generated card passed off as a screenshot,
the same screenshot reused for two different claims, and a capture dated
in the future or before the claim it is meant to prove.

It does not fetch links or open files. It checks the pack is internally
complete and honest about what each item is; a human still opens the
evidence before submitting.

Added 2026-12-25. Original implementation; the claim/evidence split is a
generic submission-review pattern, no external code reused.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field
from datetime import date
from urllib.parse import urlparse

EVIDENCE_TYPES = ("link", "screenshot", "transaction")
IMAGE_SUFFIXES = (".png", ".jpg", ".jpeg", ".webp")
PLACEHOLDER_MARKERS = ("todo", "tbd", "example.com", "example.org", "xxx",
                       "your-", "your_", "<", ">", "placeholder", "lorem")
TX_HASH = re.compile(r"^0x[0-9a-fA-F]{64}$")
SHA256 = re.compile(r"^[0-9a-fA-F]{64}$")


@dataclass
class Problem:
    claim_id: str
    code: str
    detail: str


@dataclass
class Report:
    verdict: str  # READY or NOT_READY
    problems: list[Problem] = field(default_factory=list)

    def codes(self) -> list[str]:
        return [p.code for p in self.problems]


def _is_placeholder(text: str) -> bool:
    lowered = text.lower()
    return any(marker in lowered for marker in PLACEHOLDER_MARKERS)


def _parse_date(value: object) -> date | None:
    if not isinstance(value, str):
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def _check_link(claim_id: str, item: dict, problems: list[Problem]) -> None:
    url = item.get("url", "")
    if not isinstance(url, str) or not url:
        problems.append(Problem(claim_id, "LINK_MISSING_URL", "link evidence has no url"))
        return
    if _is_placeholder(url):
        problems.append(Problem(claim_id, "PLACEHOLDER", f"placeholder link: {url}"))
        return
    parsed = urlparse(url)
    if parsed.scheme != "https" or not parsed.netloc:
        problems.append(Problem(claim_id, "LINK_NOT_HTTPS",
                                f"link is not a public https url: {url}"))
    elif parsed.hostname in ("localhost", "127.0.0.1", "::1"):
        problems.append(Problem(claim_id, "LINK_NOT_PUBLIC",
                                f"link points at a local address: {url}"))


def _check_screenshot(claim_id: str, item: dict, problems: list[Problem]) -> None:
    path = item.get("path", "")
    if not isinstance(path, str) or not path:
        problems.append(Problem(claim_id, "SCREENSHOT_MISSING_PATH",
                                "screenshot evidence has no path"))
    elif _is_placeholder(path):
        problems.append(Problem(claim_id, "PLACEHOLDER", f"placeholder path: {path}"))
    elif not path.lower().endswith(IMAGE_SUFFIXES):
        problems.append(Problem(claim_id, "SCREENSHOT_NOT_IMAGE",
                                f"screenshot path is not an image file: {path}"))
    source = item.get("source")
    if source != "real_capture":
        problems.append(Problem(
            claim_id, "SCREENSHOT_NOT_REAL_CAPTURE",
            f"screenshot source is {source!r}; a rendered or generated card "
            "is not evidence, capture the real page"))
    digest = item.get("sha256")
    if digest is not None and not (isinstance(digest, str) and SHA256.match(digest)):
        problems.append(Problem(claim_id, "SCREENSHOT_BAD_SHA256",
                                "sha256 must be 64 hex characters"))


def _check_transaction(claim_id: str, item: dict, problems: list[Problem]) -> None:
    tx = item.get("tx_hash", "")
    if not isinstance(tx, str) or not TX_HASH.match(tx):
        problems.append(Problem(claim_id, "TX_HASH_INVALID",
                                "tx_hash must be 0x plus 64 hex characters"))
    if not item.get("chain"):
        problems.append(Problem(claim_id, "TX_CHAIN_MISSING",
                                "transaction evidence must name its chain"))


CHECKERS = {"link": _check_link, "screenshot": _check_screenshot,
            "transaction": _check_transaction}


def _locator(item: dict) -> str | None:
    for key in ("url", "path", "tx_hash"):
        value = item.get(key)
        if isinstance(value, str) and value:
            return value.lower()
    return None


def check_pack(pack: dict, *, today: date | None = None) -> Report:
    """Validate a pack dict: {"claims": [claim, ...]}.

    Each claim: {"id", "claim", "requires": [evidence types],
    "evidence": [items], optional "date" (YYYY-MM-DD the claim happened)}.
    Each evidence item: {"type", ...} plus optional "captured" date.
    """
    today = today or date.today()
    problems: list[Problem] = []
    claims = pack.get("claims") if isinstance(pack, dict) else None
    if not isinstance(claims, list) or not claims:
        return Report("NOT_READY", [Problem("", "EMPTY_PACK",
                                            "pack has no claims")])

    seen_ids: set[str] = set()
    locator_owner: dict[str, str] = {}
    for claim in claims:
        claim_id = str(claim.get("id", "")).strip()
        if not claim_id:
            problems.append(Problem("", "CLAIM_MISSING_ID", "a claim has no id"))
            continue
        if claim_id in seen_ids:
            problems.append(Problem(claim_id, "DUPLICATE_CLAIM_ID",
                                    f"claim id {claim_id} appears twice"))
        seen_ids.add(claim_id)
        if not str(claim.get("claim", "")).strip():
            problems.append(Problem(claim_id, "CLAIM_EMPTY", "claim text is empty"))

        requires = claim.get("requires") or []
        unknown = [r for r in requires if r not in EVIDENCE_TYPES]
        if unknown:
            problems.append(Problem(claim_id, "UNKNOWN_REQUIREMENT",
                                    f"unknown evidence types required: {unknown}"))
        evidence = claim.get("evidence") or []
        if not evidence:
            problems.append(Problem(claim_id, "NO_EVIDENCE",
                                    "claim has no evidence attached"))
            continue

        present: set[str] = set()
        claim_date = _parse_date(claim.get("date"))
        for item in evidence:
            kind = item.get("type")
            if kind not in EVIDENCE_TYPES:
                problems.append(Problem(claim_id, "UNKNOWN_EVIDENCE_TYPE",
                                        f"evidence type {kind!r} is not one of "
                                        f"{EVIDENCE_TYPES}"))
                continue
            present.add(kind)
            CHECKERS[kind](claim_id, item, problems)
            locator = _locator(item)
            if locator is not None:
                owner = locator_owner.setdefault(locator, claim_id)
                if owner != claim_id:
                    problems.append(Problem(
                        claim_id, "EVIDENCE_REUSED",
                        f"same {kind} already used for claim {owner}; "
                        "each claim needs its own evidence"))
            captured = _parse_date(item.get("captured"))
            if item.get("captured") is not None and captured is None:
                problems.append(Problem(claim_id, "CAPTURED_DATE_INVALID",
                                        "captured must be YYYY-MM-DD"))
            elif captured is not None and captured > today:
                problems.append(Problem(claim_id, "CAPTURED_IN_FUTURE",
                                        f"evidence captured {captured}, "
                                        f"after today {today}"))
            elif captured is not None and claim_date is not None \
                    and captured < claim_date:
                problems.append(Problem(claim_id, "CAPTURED_BEFORE_CLAIM",
                                        f"evidence captured {captured}, before "
                                        f"the claim date {claim_date}"))
        for needed in requires:
            if needed in EVIDENCE_TYPES and needed not in present:
                problems.append(Problem(claim_id, "MISSING_REQUIRED_EVIDENCE",
                                        f"brief requires {needed} evidence, "
                                        "none attached"))

    return Report("READY" if not problems else "NOT_READY", problems)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Check a bounty evidence pack before submission.")
    parser.add_argument("pack", help="JSON file: {\"claims\": [...]}")
    parser.add_argument("--today", help="override today (YYYY-MM-DD), for tests")
    args = parser.parse_args(argv)
    with open(args.pack, encoding="utf-8") as handle:
        pack = json.load(handle)
    today = _parse_date(args.today) if args.today else None
    if args.today and today is None:
        parser.error("--today must be YYYY-MM-DD")
    report = check_pack(pack, today=today)
    print(report.verdict)
    for problem in report.problems:
        print(f"{problem.claim_id or '-'} {problem.code}: {problem.detail}")
    return 0 if report.verdict == "READY" else 1


if __name__ == "__main__":
    sys.exit(main())
