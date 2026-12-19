#!/usr/bin/env python3
"""Check whether an agent-trading claim reconciles internally.

Version 2 (2026-12-18) adds date-range and trades-per-day consistency
checks on top of the original daily-profit check from 2026-12-14.

A claim usually ships four numbers that must agree with each other:
how often the agent trades, the average profit per trade, the daily
profit, and (when a track record is shown) the total trades and total
profit over a stated date range. This tool recomputes each number
from the others and flags any pair that disagrees beyond a tolerance.

Examples:
    python3 check_claim.py --markets-per-hour 13 --avg-profit 839 \
        --daily-profit 3621
    python3 check_claim.py --markets-per-hour 2 --avg-profit 50 \
        --daily-profit 2400 --start-date 2026-12-01 \
        --end-date 2026-12-10 --total-trades 480 --total-profit 24000
"""

import argparse
from datetime import date

# A pair of numbers "reconciles" when their ratio stays inside this band.
# The band is deliberately wide: rounding in marketing copy is normal,
# a 3x gap is not.
RATIO_LOW = 0.8
RATIO_HIGH = 1.25


def ratio(implied: float, claimed: float) -> float:
    """Return implied / claimed, guarding against a zero claim."""
    if claimed == 0:
        return float("inf") if implied != 0 else 1.0
    return implied / claimed


def reconciles(r: float) -> bool:
    return RATIO_LOW <= r <= RATIO_HIGH


def inclusive_days(start: date, end: date) -> int:
    """Number of calendar days from start to end, both ends included."""
    if end < start:
        raise ValueError("end date is before start date")
    return (end - start).days + 1


def check_claim(
    markets_per_hour: float,
    avg_profit: float,
    daily_profit: float,
    start: date | None = None,
    end: date | None = None,
    total_trades: float | None = None,
    total_profit: float | None = None,
) -> dict:
    """Run every consistency check the supplied numbers allow.

    Returns a dict with one entry per check plus an overall verdict.
    Each check entry is {"implied": float, "claimed": float,
    "ratio": float, "ok": bool}.
    """
    if (start is None) != (end is None):
        raise ValueError("start and end dates must be given together")

    checks: dict[str, dict] = {}

    def add(name: str, implied: float, claimed: float) -> None:
        r = ratio(implied, claimed)
        checks[name] = {
            "implied": implied,
            "claimed": claimed,
            "ratio": r,
            "ok": reconciles(r),
        }

    trades_per_day = markets_per_hour * 24
    add("daily_profit", trades_per_day * avg_profit, daily_profit)

    days = None
    if start is not None and end is not None:
        days = inclusive_days(start, end)

    if days is not None and total_trades is not None:
        # Trades per day implied by the track record vs the claimed rate.
        add("trades_per_day", total_trades / days, trades_per_day)
        # Total trades implied by the claimed rate over the whole range.
        add("total_trades", trades_per_day * days, total_trades)

    if days is not None and total_profit is not None:
        add("total_profit", daily_profit * days, total_profit)

    if total_trades is not None and total_profit is not None:
        if total_trades == 0:
            raise ValueError("total trades is zero but total profit is set")
        add("avg_profit", total_profit / total_trades, avg_profit)

    verdict = (
        "RECONCILES"
        if all(c["ok"] for c in checks.values())
        else "DOES_NOT_RECONCILE"
    )
    return {"days": days, "checks": checks, "verdict": verdict}


def parse_date(text: str) -> date:
    try:
        return date.fromisoformat(text)
    except ValueError:
        raise argparse.ArgumentTypeError(
            f"expected a YYYY-MM-DD date, got {text!r}"
        ) from None


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--markets-per-hour", type=float, required=True)
    parser.add_argument("--avg-profit", type=float, required=True)
    parser.add_argument("--daily-profit", type=float, required=True)
    parser.add_argument("--start-date", type=parse_date, default=None)
    parser.add_argument("--end-date", type=parse_date, default=None)
    parser.add_argument("--total-trades", type=float, default=None)
    parser.add_argument("--total-profit", type=float, default=None)
    args = parser.parse_args()

    try:
        result = check_claim(
            markets_per_hour=args.markets_per_hour,
            avg_profit=args.avg_profit,
            daily_profit=args.daily_profit,
            start=args.start_date,
            end=args.end_date,
            total_trades=args.total_trades,
            total_profit=args.total_profit,
        )
    except ValueError as exc:
        parser.error(str(exc))

    if result["days"] is not None:
        print(f"days_in_range={result['days']}")
    for name, check in result["checks"].items():
        status = "OK" if check["ok"] else "MISMATCH"
        print(
            f"{name}: implied={check['implied']:,.2f} "
            f"claimed={check['claimed']:,.2f} "
            f"ratio={check['ratio']:.2f}x {status}"
        )
    print(f"verdict={result['verdict']}")


if __name__ == "__main__":
    main()
