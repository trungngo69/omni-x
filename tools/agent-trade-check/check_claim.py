#!/usr/bin/env python3
"""Check whether an agent-trading claim reconciles internally.

Example:
    python3 check_claim.py --markets-per-hour 13 --avg-profit 839 --daily-profit 3621
"""

import argparse


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--markets-per-hour", type=float, required=True)
    parser.add_argument("--avg-profit", type=float, required=True)
    parser.add_argument("--daily-profit", type=float, required=True)
    args = parser.parse_args()

    implied = args.markets_per_hour * 24 * args.avg_profit
    ratio = implied / args.daily_profit if args.daily_profit else float("inf")
    print(f"implied_daily_profit={implied:,.2f}")
    print(f"claimed_daily_profit={args.daily_profit:,.2f}")
    print(f"ratio={ratio:.2f}x")
    print("verdict=" + ("RECONCILES" if 0.8 <= ratio <= 1.25 else "DOES_NOT_RECONCILE"))


if __name__ == "__main__":
    main()
