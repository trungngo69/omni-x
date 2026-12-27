#!/usr/bin/env python3
"""Holder concentration metrics for a token holder list.

Added 2026-12-27 for OMNI X.

A holder count alone says almost nothing: 10,000 holders can still mean
one wallet owns 60% of supply. This tool turns a holder list (balances,
optionally labelled) into concentration numbers that are hard to spin:

- top-N share for each requested N,
- HHI (Herfindahl-Hirschman Index): sum of squared shares,
- effective holder count: 1 / HHI, the number of equal-sized holders
  that would give the same HHI,
- Gini coefficient over the listed holders,
- Nakamoto coefficient: the smallest number of largest holders whose
  combined share strictly exceeds a threshold (default: half).

Two honesty rules run through the whole tool:

1. The basis is explicit. Shares are computed against total supply when
   it is supplied, otherwise against the listed total, and the result
   says which. A top-100 explorer page is not the whole supply, and
   pretending otherwise understates every share.
2. No honest number, no number. Float inputs, negative balances, a
   listed total above total supply, and similar input problems raise
   ConcentrationError with a stable code instead of returning a
   plausible-looking estimate.

All arithmetic is exact (fractions.Fraction). Balances may be int, str
or Decimal; float is refused so binary rounding never sneaks in.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from typing import Iterable, Optional, Sequence, Tuple, Union

Number = Union[int, str, Decimal]
Holder = Union[Number, Tuple[str, Number]]

DEFAULT_TOP_NS = (1, 5, 10, 20)
DEFAULT_THRESHOLD = Fraction(1, 2)


class ConcentrationError(ValueError):
    """Refusal with a stable machine-readable code."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


def _to_fraction(value: Number, what: str) -> Fraction:
    if isinstance(value, bool):
        raise ConcentrationError("BAD_TYPE", f"{what} must be a number, not bool")
    if isinstance(value, float):
        raise ConcentrationError(
            "FLOAT_INPUT",
            f"{what} was a float; pass int, str or Decimal so the value is exact",
        )
    if isinstance(value, int):
        return Fraction(value)
    if isinstance(value, Decimal):
        if not value.is_finite():
            raise ConcentrationError("NOT_FINITE", f"{what} is not finite")
        return Fraction(value)
    if isinstance(value, str):
        text = value.strip().replace("_", "")
        if not text:
            raise ConcentrationError("EMPTY_VALUE", f"{what} is an empty string")
        # Grouped numbers like "400.000" or "1,000,000" are ambiguous
        # across locales; refuse them instead of guessing the scale.
        if "," in text:
            raise ConcentrationError(
                "GROUPED_NUMBER",
                f"{what}={value!r} contains a comma; pass a plain number",
            )
        try:
            return Fraction(Decimal(text))
        except InvalidOperation:
            raise ConcentrationError(
                "BAD_NUMBER", f"{what}={value!r} is not a plain decimal number"
            ) from None
    raise ConcentrationError(
        "BAD_TYPE", f"{what} has unsupported type {type(value).__name__}"
    )


@dataclass
class Concentration:
    holder_count: int                 # non-zero, non-excluded holders
    zero_balance_count: int
    excluded_count: int
    excluded_total: Fraction
    listed_total: Fraction            # non-excluded listed balances
    basis: str                        # "total_supply" or "listed_total"
    basis_total: Fraction
    coverage: Optional[Fraction]      # listed+excluded / supply, if known
    top_shares: dict                  # n -> Fraction share of basis
    largest_share: Fraction
    hhi: Fraction                     # 0..1 scale, listed holders only
    hhi_points: Fraction              # 0..10000 scale
    hhi_is_lower_bound: bool          # True when the list is partial
    effective_holders: Fraction       # 1 / hhi
    gini: Fraction                    # over listed holders
    nakamoto: Optional[int]           # None if threshold unreachable in list
    threshold: Fraction
    warnings: list = field(default_factory=list)


def analyze(
    holders: Iterable[Holder],
    total_supply: Optional[Number] = None,
    top_ns: Sequence[int] = DEFAULT_TOP_NS,
    exclude_labels: Iterable[str] = (),
    threshold: Number = DEFAULT_THRESHOLD,
) -> Concentration:
    """Compute concentration metrics for a holder list.

    holders: balances, or (label, balance) pairs. Duplicate labels are
    merged (the same wallet split across export rows is one holder) and
    reported in warnings. exclude_labels removes labelled holders such
    as a burn address or an LP pool before computing metrics; their
    total is reported separately so the exclusion stays visible.
    """
    thr = (
        threshold
        if isinstance(threshold, Fraction)
        else _to_fraction(threshold, "threshold")
    )
    if not Fraction(0) < thr < Fraction(1):
        raise ConcentrationError(
            "BAD_THRESHOLD", "threshold must be strictly between 0 and 1"
        )
    for n in top_ns:
        if isinstance(n, bool) or not isinstance(n, int) or n <= 0:
            raise ConcentrationError(
                "BAD_TOP_N", f"top_ns entries must be positive ints, got {n!r}"
            )

    excluded = {str(label) for label in exclude_labels}
    merged: dict = {}
    warnings: list = []
    auto = 0
    for entry in holders:
        if isinstance(entry, (tuple, list)) and len(entry) == 2:
            label, raw = str(entry[0]), entry[1]
        else:
            auto += 1
            label, raw = f"#{auto}", entry
        balance = _to_fraction(raw, f"balance of {label}")
        if balance < 0:
            raise ConcentrationError(
                "NEGATIVE_BALANCE", f"balance of {label} is negative"
            )
        if label in merged:
            warnings.append(f"DUPLICATE_LABEL_MERGED:{label}")
            merged[label] += balance
        else:
            merged[label] = balance

    if not merged:
        raise ConcentrationError("EMPTY_LIST", "holder list is empty")

    unknown_excluded = excluded - set(merged)
    if unknown_excluded:
        raise ConcentrationError(
            "UNKNOWN_EXCLUDE_LABEL",
            f"exclude_labels not present in holder list: {sorted(unknown_excluded)}",
        )

    excluded_total = sum(
        (bal for label, bal in merged.items() if label in excluded), Fraction(0)
    )
    excluded_count = sum(1 for label in merged if label in excluded)
    active = [bal for label, bal in merged.items() if label not in excluded]
    zero_balance_count = sum(1 for bal in active if bal == 0)
    balances = sorted((bal for bal in active if bal > 0), reverse=True)
    if not balances:
        raise ConcentrationError(
            "NO_POSITIVE_BALANCE", "no non-excluded holder has a positive balance"
        )

    listed_total = sum(balances, Fraction(0))
    coverage: Optional[Fraction] = None
    if total_supply is not None:
        supply = _to_fraction(total_supply, "total_supply")
        if supply <= 0:
            raise ConcentrationError("BAD_SUPPLY", "total_supply must be positive")
        accounted = listed_total + excluded_total
        if accounted > supply:
            raise ConcentrationError(
                "EXCEEDS_SUPPLY",
                "listed balances add up to more than total_supply; "
                "the list and the supply figure disagree",
            )
        coverage = accounted / supply
        basis, basis_total = "total_supply", supply
        if coverage < 1:
            warnings.append("PARTIAL_LIST")
    else:
        basis, basis_total = "listed_total", listed_total
        warnings.append("NO_TOTAL_SUPPLY_BASIS_IS_LISTED_TOTAL")

    shares = [bal / basis_total for bal in balances]
    top_shares = {}
    for n in top_ns:
        top_shares[n] = sum(shares[:n], Fraction(0))
        if n > len(shares):
            warnings.append(f"TOP_N_CAPPED_AT_HOLDER_COUNT:{n}")

    hhi = sum((share * share for share in shares), Fraction(0))
    hhi_is_lower_bound = coverage is not None and coverage < 1
    if hhi_is_lower_bound:
        warnings.append("HHI_IS_LOWER_BOUND")

    # Gini over the listed holders only: it describes inequality inside
    # the list, so it is computed against the listed total, not supply.
    ascending = sorted(balances)
    count = len(ascending)
    weighted = sum(
        (Fraction(i + 1) * bal for i, bal in enumerate(ascending)), Fraction(0)
    )
    gini = (2 * weighted) / (count * listed_total) - Fraction(count + 1, count)

    nakamoto: Optional[int] = None
    running = Fraction(0)
    for i, share in enumerate(shares, start=1):
        running += share
        if running > thr:
            nakamoto = i
            break
    if nakamoto is None:
        warnings.append("THRESHOLD_NOT_REACHED_IN_LIST")

    largest_share = shares[0]
    if largest_share > Fraction(1, 2):
        warnings.append("SINGLE_HOLDER_MAJORITY")
    if zero_balance_count:
        warnings.append(f"ZERO_BALANCE_HOLDERS:{zero_balance_count}")
    if excluded_count:
        warnings.append(f"EXCLUDED_HOLDERS:{excluded_count}")

    return Concentration(
        holder_count=count,
        zero_balance_count=zero_balance_count,
        excluded_count=excluded_count,
        excluded_total=excluded_total,
        listed_total=listed_total,
        basis=basis,
        basis_total=basis_total,
        coverage=coverage,
        top_shares=top_shares,
        largest_share=largest_share,
        hhi=hhi,
        hhi_points=hhi * 10_000,
        hhi_is_lower_bound=hhi_is_lower_bound,
        effective_holders=Fraction(1, 1) / hhi,
        gini=gini,
        nakamoto=nakamoto,
        threshold=thr,
        warnings=warnings,
    )


def _pct(share: Fraction) -> str:
    return f"{float(share) * 100:.4f}%"


def to_jsonable(result: Concentration) -> dict:
    return {
        "holder_count": result.holder_count,
        "zero_balance_count": result.zero_balance_count,
        "excluded_count": result.excluded_count,
        "excluded_total": str(result.excluded_total),
        "listed_total": str(result.listed_total),
        "basis": result.basis,
        "basis_total": str(result.basis_total),
        "coverage": None if result.coverage is None else _pct(result.coverage),
        "top_shares": {
            f"top_{n}": _pct(share)
            for n, share in sorted(result.top_shares.items())
        },
        "largest_share": _pct(result.largest_share),
        "hhi": f"{float(result.hhi):.6f}",
        "hhi_points": f"{float(result.hhi_points):.1f}",
        "hhi_is_lower_bound": result.hhi_is_lower_bound,
        "effective_holders": f"{float(result.effective_holders):.2f}",
        "gini": f"{float(result.gini):.6f}",
        "nakamoto": result.nakamoto,
        "threshold": _pct(result.threshold),
        "warnings": result.warnings,
    }


def _read_csv(path: str) -> list:
    holders = []
    with open(path, newline="", encoding="utf-8") as handle:
        for row in csv.reader(handle):
            if not row or all(not cell.strip() for cell in row):
                continue
            if len(row) == 1:
                holders.append(row[0].strip())
            elif len(row) == 2:
                holders.append((row[0].strip(), row[1].strip()))
            else:
                raise ConcentrationError(
                    "BAD_CSV_ROW", f"expected label,balance or balance, got {row!r}"
                )
    return holders


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Holder concentration: top-N share, HHI, Gini, Nakamoto."
    )
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--balances", help="comma-separated balances, e.g. 100,50,25")
    source.add_argument("--file", help="CSV file: balance or label,balance per line")
    parser.add_argument("--total-supply", help="total supply the shares are of")
    parser.add_argument("--top", default="1,5,10,20", help="top-N values, comma list")
    parser.add_argument(
        "--exclude", default="", help="comma-separated labels to exclude (burn, LP)"
    )
    parser.add_argument(
        "--threshold", default="0.5", help="Nakamoto threshold share, default 0.5"
    )
    args = parser.parse_args(argv)

    try:
        holders = (
            [part.strip() for part in args.balances.split(",") if part.strip()]
            if args.balances
            else _read_csv(args.file)
        )
        result = analyze(
            holders,
            total_supply=args.total_supply,
            top_ns=[int(part) for part in args.top.split(",") if part.strip()],
            exclude_labels=[p.strip() for p in args.exclude.split(",") if p.strip()],
            threshold=args.threshold,
        )
    except ConcentrationError as error:
        print(json.dumps({"error": error.code, "message": str(error)}))
        return 2
    except (OSError, ValueError) as error:
        print(json.dumps({"error": "BAD_INPUT", "message": str(error)}))
        return 2
    print(json.dumps(to_jsonable(result), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
