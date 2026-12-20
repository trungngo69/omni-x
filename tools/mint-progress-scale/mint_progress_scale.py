#!/usr/bin/env python3
"""Decide what scale a mint-progress getter is returning.

A progress number read from a contract is meaningless until its
scale is pinned down. Three shapes show up in practice:

- ``raw``: the getter returns the mint count itself, as an NFT
  ``totalSupply()`` normally does (9425 means 9425 minted).
- ``scaled``: the getter returns a token amount, so the count is
  ``raw / 10**decimals`` (9425 * 10**18 means 9425 whole tokens).
- ``per_mint``: each mint issues a fixed amount, so the count is
  ``raw / (per_mint * 10**decimals)``. A getter documented as
  ``totalSupply() / 400000`` estimates mints this way.

Picking the wrong shape does not produce a slightly wrong number.
It produces a number that is off by a factor of 10**18 or more,
which then poisons every downstream decision (how full is the
mint, is it nearly sold out, did progress move at all).

This tool never guesses. It builds every candidate interpretation,
keeps the ones that are exact integers and consistent with the
facts you supply (previous count, cap), and refuses with
``AMBIGUOUS`` or ``NO_MATCH`` when the facts do not single out one
scale. A refused answer is the correct output: re-read the getter
or supply the missing fact instead of writing a wrong count down.

Added 2026-12-20. Standard library only, no network calls.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field
from fractions import Fraction

DEFAULT_DECIMALS = 18
# A candidate further than this from the previous count, as a
# fraction of that count, is not accepted as "the same series"
# when another candidate sits inside the band. Progress can jump
# faster than this in a hot mint; that is exactly why the tool
# refuses rather than silently switching scale.
DEFAULT_TOLERANCE = Fraction(1, 4)


@dataclass
class Candidate:
    name: str
    count: Fraction
    exact: bool
    remainder: int
    reasons: list[str] = field(default_factory=list)

    @property
    def plausible(self) -> bool:
        return not self.reasons

    def as_dict(self) -> dict:
        return {
            "scale": self.name,
            "count": int(self.count) if self.count.denominator == 1
                     else f"{self.count.numerator}/{self.count.denominator}",
            "exact": self.exact,
            "remainder": self.remainder,
            "rejected_because": list(self.reasons),
        }


def parse_raw(text: str) -> int:
    """Parse a raw getter value: decimal or 0x-prefixed hex.

    Grouped forms such as ``9,425`` or ``9.425`` are rejected for
    raw values: a separator in a machine-read number usually means
    somebody copied a display string, and display strings round.
    """
    cleaned = text.strip().replace("_", "")
    if not cleaned:
        raise ValueError("empty raw value")
    if cleaned.lower().startswith("0x"):
        return int(cleaned, 16)
    if re.fullmatch(r"[0-9]+", cleaned):
        return int(cleaned)
    raise ValueError(
        f"raw value {text!r} is not a plain decimal or 0x hex integer; "
        "grouped or decimal-point forms look like copied display text"
    )


def parse_per_mint(text: str) -> int:
    """Parse a per-mint amount written for humans.

    Documentation writes this number grouped, in either convention:
    ``400,000`` and ``400.000`` both mean four hundred thousand.
    A naive float parse reads the second as 400, shrinking the
    divisor a thousandfold and inflating the mint count by the
    same factor. Only accept a separator when every group after
    the first has exactly three digits, which is what makes it a
    thousands separator rather than a decimal point.
    """
    cleaned = text.strip().replace("_", "")
    if re.fullmatch(r"[0-9]+", cleaned):
        value = int(cleaned)
    elif re.fullmatch(r"[0-9]{1,3}([.,][0-9]{3})+", cleaned):
        value = int(re.sub(r"[.,]", "", cleaned))
    else:
        raise ValueError(
            f"per-mint amount {text!r} is ambiguous: use a plain integer "
            "or thousands groups of exactly three digits (400000, "
            "400,000, 400.000); a form like 400.5 could be a decimal"
        )
    if value <= 0:
        raise ValueError("per-mint amount must be positive")
    return value


def build_candidates(raw: int, per_mint: int | None,
                     decimals: int) -> list[Candidate]:
    if raw < 0:
        raise ValueError("raw value cannot be negative")
    if decimals < 0:
        raise ValueError("decimals cannot be negative")
    unit = 10 ** decimals
    shapes: list[tuple[str, int]] = [("raw", 1)]
    if decimals:
        shapes.append(("scaled", unit))
    if per_mint is not None:
        if per_mint <= 0:
            raise ValueError("per-mint amount must be positive")
        shapes.append(("per_mint", per_mint * unit))
    candidates = []
    for name, divisor in shapes:
        quotient, remainder = divmod(raw, divisor)
        exact = remainder == 0
        count = Fraction(raw, divisor)
        candidate = Candidate(name, count, exact, remainder)
        if not exact:
            candidate.reasons.append(
                f"not a whole number of mints at this scale "
                f"(remainder {remainder} of divisor {divisor})"
            )
        candidates.append(candidate)
    return candidates


def interpret(raw: int, previous: int | None = None,
              cap: int | None = None, per_mint: int | None = None,
              decimals: int = DEFAULT_DECIMALS,
              tolerance: Fraction = DEFAULT_TOLERANCE) -> dict:
    """Return a verdict dict; see module docstring for the rules."""
    if previous is not None and previous < 0:
        raise ValueError("previous count cannot be negative")
    if cap is not None and cap <= 0:
        raise ValueError("cap must be positive")

    candidates = build_candidates(raw, per_mint, decimals)

    if raw == 0:
        # Every scale agrees on the count; only the scale is unknown.
        return {
            "verdict": "CHOSEN",
            "count": 0,
            "scale": None,
            "note": "raw is 0, so every scale gives count 0; "
                    "the scale itself is still undetermined",
            "candidates": [c.as_dict() for c in candidates],
        }

    for candidate in candidates:
        if not candidate.exact:
            continue
        count = int(candidate.count)
        if cap is not None and count > cap:
            candidate.reasons.append(f"count {count} exceeds cap {cap}")
        if previous is not None and count < previous:
            candidate.reasons.append(
                f"count {count} is below previous count {previous}; "
                "mint progress does not run backwards"
            )

    plausible = [c for c in candidates if c.plausible]
    result: dict = {"candidates": [c.as_dict() for c in candidates]}

    if not plausible:
        result.update(
            verdict="NO_MATCH",
            count=None,
            scale=None,
            note="no scale fits the supplied facts; do not record a "
                 "count, re-read the getter and check the facts",
        )
        return result

    if len(plausible) == 1:
        chosen = plausible[0]
        result.update(verdict="CHOSEN", count=int(chosen.count),
                      scale=chosen.name, note="only one scale fits")
        return result

    # Several scales fit the hard facts. The previous count is the
    # tie-breaker, and only when it singles one candidate out.
    if previous:
        inside = [
            c for c in plausible
            if abs(int(c.count) - previous) <= tolerance * previous
        ]
        if len(inside) == 1:
            chosen = inside[0]
            result.update(
                verdict="CHOSEN", count=int(chosen.count),
                scale=chosen.name,
                note=f"only this scale is within {tolerance} of the "
                     f"previous count {previous}",
            )
            return result

    result.update(
        verdict="AMBIGUOUS",
        count=None,
        scale=None,
        note="more than one scale fits; supply the previous count, "
             "the cap, or the per-mint amount to single one out",
    )
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Decide the scale of a mint-progress getter value.")
    parser.add_argument("--raw", required=True,
                        help="raw getter value, decimal or 0x hex")
    parser.add_argument("--previous", type=int, default=None,
                        help="last known mint count in this series")
    parser.add_argument("--cap", type=int, default=None,
                        help="maximum possible mint count, if known")
    parser.add_argument("--per-mint", default=None,
                        help="tokens issued per mint, e.g. 400000 or 400.000")
    parser.add_argument("--decimals", type=int, default=DEFAULT_DECIMALS)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    try:
        raw = parse_raw(args.raw)
        per_mint = (parse_per_mint(args.per_mint)
                    if args.per_mint is not None else None)
        result = interpret(raw, previous=args.previous, cap=args.cap,
                           per_mint=per_mint, decimals=args.decimals)
    except ValueError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"{result['verdict']}: count={result['count']} "
              f"scale={result['scale']}")
        print(f"  {result['note']}")
        for candidate in result["candidates"]:
            line = (f"  {candidate['scale']}: count={candidate['count']}")
            if candidate["rejected_because"]:
                line += " rejected: " + "; ".join(
                    candidate["rejected_because"])
            print(line)
    return 0 if result["verdict"] == "CHOSEN" else 1


if __name__ == "__main__":
    raise SystemExit(main())
