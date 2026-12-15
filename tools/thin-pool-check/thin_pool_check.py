#!/usr/bin/env python3
"""Thin-pool check: is your bag too big for the pool you would sell into?

Written 2026-12-15 for OMNI X. Original code, no dependencies.

The question this answers before any exit: if I sold my whole bag into
this pool, how large is the bag compared with the pool itself, and how
concentrated is supply among the top holders? A bag that is a double
digit percentage of the pool cannot exit at the quoted price, and a
top-10 share above half the supply means a few wallets can move the
price without you.

Worked example (public numbers from 2026-12-14, see README.md):
bag $10,228, main pool $82,929.88, top-10 holders 54.8% of supply.
Bag is 12.3% of the pool: verdict THIN.
"""

import argparse
import json
import sys


def assess(pool_value, bag_value, top10_share_pct):
    """Return (bag_pct_of_pool, verdict, reasons). Raises ValueError on bad input."""
    if pool_value <= 0:
        raise ValueError("pool value must be positive")
    if bag_value < 0:
        raise ValueError("bag value cannot be negative")
    if not 0 <= top10_share_pct <= 100:
        raise ValueError("top-10 share must be between 0 and 100 percent")

    bag_pct = bag_value / pool_value * 100
    reasons = []

    if bag_pct >= 10:
        reasons.append(
            f"bag is {bag_pct:.1f}% of the pool: a full exit would move "
            "the price hard, the quoted value is not what you would get"
        )
    elif bag_pct >= 5:
        reasons.append(
            f"bag is {bag_pct:.1f}% of the pool: expect visible slippage "
            "on a full exit, split the sale"
        )

    if top10_share_pct >= 50:
        reasons.append(
            f"top 10 holders own {top10_share_pct:.1f}% of supply: "
            "a few wallets can drain or crash this pool without you"
        )
    elif top10_share_pct >= 35:
        reasons.append(
            f"top 10 holders own {top10_share_pct:.1f}% of supply: "
            "concentration is worth watching before sizing up"
        )

    if bag_pct >= 10 or top10_share_pct >= 50:
        verdict = "THIN"
    elif bag_pct >= 5 or top10_share_pct >= 35:
        verdict = "CAUTION"
    else:
        verdict = "OK"
        reasons.append(
            f"bag is {bag_pct:.1f}% of the pool and top 10 hold "
            f"{top10_share_pct:.1f}%: exit size looks proportionate"
        )

    return bag_pct, verdict, reasons


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Check whether a bag is too large for its exit pool."
    )
    parser.add_argument("--pool", type=float, required=True,
                        help="total pool value in USD")
    parser.add_argument("--bag", type=float, required=True,
                        help="your position value in USD at quoted price")
    parser.add_argument("--top10", type=float, required=True,
                        help="share of supply held by top 10 holders, percent")
    parser.add_argument("--json", action="store_true", help="emit JSON")
    args = parser.parse_args(argv)

    try:
        bag_pct, verdict, reasons = assess(args.pool, args.bag, args.top10)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps({
            "pool_value_usd": args.pool,
            "bag_value_usd": args.bag,
            "bag_pct_of_pool": round(bag_pct, 2),
            "top10_share_pct": args.top10,
            "verdict": verdict,
            "reasons": reasons,
        }, indent=2))
    else:
        print(f"bag is {bag_pct:.1f}% of the pool")
        print(f"verdict: {verdict}")
        for reason in reasons:
            print(f"- {reason}")

    return 0 if verdict == "OK" else 1


if __name__ == "__main__":
    sys.exit(main())
