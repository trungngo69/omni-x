#!/usr/bin/env python3
"""Estimate what a sale into a constant-product (x * y = k) pool returns.

Built 2026-12-26 for OMNI X. Original implementation; the underlying
constant-product formula and the fee-on-input convention are the public
model documented by Uniswap (see README for sources). No code was copied.

Why this exists
---------------
A quoted "price" for a thin pool is the spot price of the next infinitesimal
unit, not what a real sale receives. Selling pushes the pool along its
curve, so the average execution price is always worse than spot, and the
gap grows with trade size relative to reserves. This module makes that gap
explicit before anyone signs a swap:

* ``estimate_exit`` returns the expected output, the spot and execution
  prices, and the total price impact split into the part caused by the
  pool fee and the part caused by moving along the curve.
* ``max_amount_for_impact`` inverts the formula: given a hard cap on total
  impact, how much can be sold at most? If the cap is at or below the fee
  itself, no positive sale can satisfy it, and the function refuses instead
  of returning a misleading zero or negative amount.

All arithmetic uses ``fractions.Fraction`` so results are exact for the
given inputs; rounding happens only when formatting for display. Inputs are
accepted as int, str or Decimal (never float, which would smuggle binary
rounding into a money calculation).

Limits (stated, not hidden)
---------------------------
* Single pool, single hop. No routing, no split across pools.
* Reserves are taken as given; this tool does not fetch them and cannot
  know whether they are stale or about to change.
* No gas, no MEV/sandwich risk, no transfer taxes or rebasing tokens.
  A token with a transfer tax breaks the reserve accounting assumed here.
* The fee is modelled as taken from the input, matching the classic
  constant-product AMM design. Pools that take the fee differently need a
  different formula.
"""

from __future__ import annotations

import argparse
import json
import sys
from decimal import Decimal, InvalidOperation
from fractions import Fraction

__all__ = ["ExitEstimate", "estimate_exit", "max_amount_for_impact", "Refusal"]

BPS = 10_000


class Refusal(ValueError):
    """Raised when the inputs cannot support an honest estimate.

    ``code`` is a stable machine-readable reason; the message is for humans.
    """

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


def _to_fraction(value, name: str) -> Fraction:
    """Convert an exact numeric input to Fraction, refusing floats."""
    if isinstance(value, bool):
        raise Refusal("BAD_TYPE", f"{name} must be a number, not a bool")
    if isinstance(value, float):
        raise Refusal(
            "FLOAT_INPUT",
            f"{name} was passed as float; pass int, str or Decimal so the "
            "value is exact",
        )
    if isinstance(value, Fraction):
        return value
    if isinstance(value, int):
        return Fraction(value)
    if isinstance(value, Decimal):
        if not value.is_finite():
            raise Refusal("NOT_FINITE", f"{name} must be finite")
        return Fraction(value)
    if isinstance(value, str):
        text = value.strip().replace("_", "")
        if not text:
            raise Refusal("EMPTY_INPUT", f"{name} is empty")
        try:
            dec = Decimal(text)
        except InvalidOperation:
            raise Refusal("BAD_NUMBER", f"{name} is not a number: {value!r}")
        if not dec.is_finite():
            raise Refusal("NOT_FINITE", f"{name} must be finite")
        return Fraction(dec)
    raise Refusal("BAD_TYPE", f"{name} has unsupported type {type(value).__name__}")


def _positive(value, name: str) -> Fraction:
    frac = _to_fraction(value, name)
    if frac <= 0:
        raise Refusal("NOT_POSITIVE", f"{name} must be > 0, got {value!r}")
    return frac


def _fee_fraction(fee_bps) -> Fraction:
    fee = _to_fraction(fee_bps, "fee_bps")
    if fee < 0:
        raise Refusal("NEGATIVE_FEE", "fee_bps must be >= 0")
    if fee >= BPS:
        raise Refusal(
            "FEE_TOO_HIGH",
            "fee_bps must be < 10000; a fee of 100% or more leaves nothing "
            "to swap with",
        )
    return fee / BPS


class ExitEstimate:
    """Result of :func:`estimate_exit`. All numeric fields are Fractions."""

    __slots__ = (
        "amount_in",
        "amount_out",
        "spot_price",
        "execution_price",
        "impact_total",
        "impact_fee_only",
        "impact_curve_only",
        "min_out",
        "share_of_token_reserve",
        "warnings",
    )

    def __init__(self, **fields) -> None:
        for key in self.__slots__:
            setattr(self, key, fields[key])

    def as_dict(self) -> dict:
        """JSON-friendly view; numbers rendered as decimal strings."""

        def dec(frac: Fraction) -> str:
            return format(Decimal(frac.numerator) / Decimal(frac.denominator), "f")

        return {
            "amount_in": dec(self.amount_in),
            "amount_out": dec(self.amount_out),
            "spot_price": dec(self.spot_price),
            "execution_price": dec(self.execution_price),
            "impact_total_pct": dec(self.impact_total * 100),
            "impact_fee_only_pct": dec(self.impact_fee_only * 100),
            "impact_curve_only_pct": dec(self.impact_curve_only * 100),
            "min_out": None if self.min_out is None else dec(self.min_out),
            "share_of_token_reserve_pct": dec(self.share_of_token_reserve * 100),
            "warnings": list(self.warnings),
        }


def estimate_exit(
    reserve_token,
    reserve_quote,
    amount_in,
    fee_bps=30,
    slippage_tolerance_bps=None,
) -> ExitEstimate:
    """Estimate selling ``amount_in`` of the token into the pool.

    ``reserve_token`` / ``reserve_quote`` are the pool reserves of the token
    being sold and of the asset received. ``fee_bps`` is the pool fee in
    basis points (30 = 0.30%, the classic default). When
    ``slippage_tolerance_bps`` is given, ``min_out`` is the smallest output
    that tolerance would accept relative to the estimate.
    """
    r_token = _positive(reserve_token, "reserve_token")
    r_quote = _positive(reserve_quote, "reserve_quote")
    amount = _positive(amount_in, "amount_in")
    fee = _fee_fraction(fee_bps)

    if slippage_tolerance_bps is None:
        tolerance = None
    else:
        tol_bps = _to_fraction(slippage_tolerance_bps, "slippage_tolerance_bps")
        if tol_bps < 0 or tol_bps >= BPS:
            raise Refusal(
                "BAD_TOLERANCE",
                "slippage_tolerance_bps must be in [0, 10000)",
            )
        tolerance = tol_bps / BPS

    effective_in = amount * (1 - fee)
    amount_out = r_quote * effective_in / (r_token + effective_in)

    spot_price = r_quote / r_token
    execution_price = amount_out / amount
    impact_total = 1 - execution_price / spot_price

    # Counterfactual with no fee isolates the curve (depth) component;
    # the remainder of the total impact is attributable to the fee.
    out_no_fee = r_quote * amount / (r_token + amount)
    impact_curve_only = 1 - (out_no_fee / amount) / spot_price
    impact_fee_only = impact_total - impact_curve_only

    share = amount / r_token
    warnings = []
    if share >= Fraction(1, 10):
        warnings.append(
            "sale is at least 10% of the token reserve; expect severe "
            "price impact and consider splitting or a limit order"
        )
    if impact_total >= Fraction(5, 100):
        warnings.append("total price impact is at least 5%")
    if amount_out >= r_quote * Fraction(9, 10):
        warnings.append(
            "sale would drain at least 90% of the quote reserve; the pool "
            "is effectively one-sided after this trade"
        )

    return ExitEstimate(
        amount_in=amount,
        amount_out=amount_out,
        spot_price=spot_price,
        execution_price=execution_price,
        impact_total=impact_total,
        impact_fee_only=impact_fee_only,
        impact_curve_only=impact_curve_only,
        min_out=None if tolerance is None else amount_out * (1 - tolerance),
        share_of_token_reserve=share,
        warnings=warnings,
    )


def max_amount_for_impact(reserve_token, max_impact_bps, fee_bps=30) -> Fraction:
    """Largest sale whose total price impact stays within the cap.

    Derivation: execution/spot = (1 - f) / (1 + a(1 - f)/R), where ``a`` is
    the amount sold, ``R`` the token reserve and ``f`` the fee fraction.
    Setting impact = p and solving for ``a`` gives
    ``a = R (p - f) / ((1 - p)(1 - f))``. When ``p <= f`` the fee alone
    already meets or exceeds the cap, so no positive sale qualifies and
    this raises :class:`Refusal` with code ``CAP_BELOW_FEE``.
    """
    r_token = _positive(reserve_token, "reserve_token")
    fee = _fee_fraction(fee_bps)
    cap_bps = _to_fraction(max_impact_bps, "max_impact_bps")
    if cap_bps <= 0:
        raise Refusal("BAD_CAP", "max_impact_bps must be > 0")
    if cap_bps >= BPS:
        raise Refusal(
            "BAD_CAP",
            "max_impact_bps must be < 10000; a 100% impact cap is not a cap",
        )
    cap = cap_bps / BPS
    if cap <= fee:
        raise Refusal(
            "CAP_BELOW_FEE",
            "impact cap is at or below the pool fee, so no positive sale "
            "can stay within it",
        )
    return r_token * (cap - fee) / ((1 - cap) * (1 - fee))


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Estimate a sale into a constant-product pool."
    )
    parser.add_argument("--reserve-token", required=True)
    parser.add_argument("--reserve-quote", required=True)
    parser.add_argument("--amount-in", required=True)
    parser.add_argument("--fee-bps", default="30")
    parser.add_argument("--slippage-tolerance-bps", default=None)
    parser.add_argument(
        "--max-impact-bps",
        default=None,
        help="also report the largest sale within this total impact cap",
    )
    args = parser.parse_args(argv)

    try:
        estimate = estimate_exit(
            args.reserve_token,
            args.reserve_quote,
            args.amount_in,
            fee_bps=args.fee_bps,
            slippage_tolerance_bps=args.slippage_tolerance_bps,
        )
        result = estimate.as_dict()
        if args.max_impact_bps is not None:
            biggest = max_amount_for_impact(
                args.reserve_token, args.max_impact_bps, fee_bps=args.fee_bps
            )
            result["max_amount_for_impact"] = format(
                Decimal(biggest.numerator) / Decimal(biggest.denominator), "f"
            )
    except Refusal as exc:
        print(json.dumps({"refused": exc.code, "reason": str(exc)}))
        return 2

    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
