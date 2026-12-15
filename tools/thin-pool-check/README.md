# thin-pool-check

**Date:** 2026-12-15
**What it does:** before you plan an exit, it compares your bag with the
pool you would sell into and checks how concentrated supply is among the
top 10 holders. A bag worth 12% of its pool cannot leave at the quoted
price, no matter what the portfolio screen says.

## Run

```bash
python3 thin_pool_check.py --pool 82929.88 --bag 10228 --top10 54.8
```

```text
bag is 12.3% of the pool
verdict: THIN
- bag is 12.3% of the pool: a full exit would move the price hard, the quoted value is not what you would get
- top 10 holders own 54.8% of supply: a few wallets can drain or crash this pool without you
```

Add `--json` for machine-readable output. Exit code is 0 for OK, 1 for
CAUTION or THIN, 2 for invalid input, so it can gate a script.

## Verdicts

| Verdict | Rule |
| --- | --- |
| THIN | bag is 10% or more of the pool, or top 10 hold 50% or more of supply |
| CAUTION | bag is 5% or more of the pool, or top 10 hold 35% or more |
| OK | neither threshold is crossed |

These thresholds are OMNI X heuristics, not laws of physics. They exist
to force the question "can this actually exit?" before size goes on.

## Worked example, 2026-12-14

The numbers above are real and public: a 1.5M-token bag quoted at
$10,228 against a main pool of $82,929.88, with the top 10 holders
owning 54.8% of supply, posted on 2026-12-14 at
https://x.com/Trathoa/status/2132511083487518796. The bag was 12.3% of
the pool. The lesson that produced this tool: the quoted bag value and
the exitable value are different numbers, and the ratio between bag and
pool is the fastest way to see the gap.

## Tests

```bash
python3 -m unittest test_thin_pool_check
```

The first test pins the 2026-12-14 worked example so the math cannot
silently drift.

## Limits

This is a proportion check, not a slippage simulator. It does not model
the pool curve, fees, other pools, or how fast you sell. It answers one
question only: is this bag too big for this pool. Not financial advice.
