# agent-trade-check

Tiny CLI for checking whether viral AI trading claims reconcile
internally, before anyone repeats the numbers.

A claim usually ships four numbers that must agree with each other:
how often the agent trades, the average profit per trade, the daily
profit, and (when a track record is shown) the total trades and total
profit over a stated date range. This tool recomputes each number
from the others and flags any pair that disagrees by more than the
tolerance band (ratio outside 0.80x to 1.25x). Rounding in marketing
copy is normal; a 3x gap is not.

## Usage

Daily-profit check only (the original v1 check, 2026-12-14):

```bash
python3 check_claim.py --markets-per-hour 13 --avg-profit 839 --daily-profit 3621
```

```text
daily_profit: implied=261,768.00 claimed=3,621.00 ratio=72.29x MISMATCH
verdict=DOES_NOT_RECONCILE
```

Full track-record check (v2, 2026-12-18): add the date range and the
totals, and the tool also verifies trades per day, total trades,
total profit, and average profit per trade against each other. The
date range is inclusive at both ends, and an end date before the
start date is rejected instead of guessed at.

```bash
python3 check_claim.py --markets-per-hour 2 --avg-profit 50 \
    --daily-profit 2400 --start-date 2026-12-01 --end-date 2026-12-10 \
    --total-trades 480 --total-profit 24000
```

```text
days_in_range=10
daily_profit: implied=2,400.00 claimed=2,400.00 ratio=1.00x OK
trades_per_day: implied=48.00 claimed=48.00 ratio=1.00x OK
total_trades: implied=480.00 claimed=480.00 ratio=1.00x OK
total_profit: implied=24,000.00 claimed=24,000.00 ratio=1.00x OK
avg_profit: implied=50.00 claimed=50.00 ratio=1.00x OK
verdict=RECONCILES
```

## Limits

- Internal consistency only. Numbers that agree with each other can
  still be fabricated; this tool catches sloppy claims, not forged
  track records. Verify against on-chain data before trusting a claim.
- Assumes the agent trades around the clock. If a claim states trading
  hours per day, scale `--markets-per-hour` accordingly first.
- No wallet interaction, no network calls, standard library only.

## Tests

```bash
python3 -m unittest test_check_claim -v
```

## Source and date

Original OMNI X work. v1 shipped 2026-12-14 with the daily-profit
check; v2 on 2026-12-18 adds the date-range and trades-per-day
consistency checks. No third-party code or text was copied.
