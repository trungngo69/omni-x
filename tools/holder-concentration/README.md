# holder-concentration

Turn a token holder list into concentration numbers that are hard to
spin. Added 2026-12-27.

A holder count alone says almost nothing: 10,000 holders can still mean
one wallet owns 60% of supply. What matters is how the supply is
spread, and that takes more than one number:

- **Top-N share** — how much the largest 1 / 5 / 10 / 20 holders own.
- **HHI** (Herfindahl-Hirschman Index) — sum of squared shares, on the
  0–10,000 points scale antitrust regulators use. Squaring gives big
  holders disproportionate weight, which is the point.
- **Effective holders** — `1 / HHI`: the number of equal-sized holders
  that would produce the same HHI. Easier to reason about than points.
- **Gini coefficient** — inequality inside the listed holders, 0 for
  perfectly equal, approaching 1 when one holder has everything.
- **Nakamoto coefficient** — the smallest number of largest holders
  whose combined share strictly exceeds a threshold (default: half).
  Exactly half is not a majority, so 25% + 25% needs a third holder.

## Usage

```bash
python3 holder_concentration.py \
  --balances 300000,250000,120000,80000 \
  --total-supply 1000000

python3 holder_concentration.py \
  --file holders.csv \
  --total-supply 1000000 \
  --exclude burn,lp-pool
```

`holders.csv` is one holder per line, either `balance` or
`label,balance`. Output is JSON with every metric above plus warnings.

As a library:

```python
from holder_concentration import analyze

result = analyze(
    [("burn", 500_000), ("team", 120_000), ("lp", 80_000), 30_000, 25_000],
    total_supply=1_000_000,
    exclude_labels=["burn"],
)
print(result.top_shares[1], result.hhi_points, result.nakamoto)
```

All arithmetic is exact (`fractions.Fraction`). Balances may be `int`,
`str` or `Decimal`; `float` is refused on purpose so binary rounding
never sneaks into a supply calculation.

## The basis is explicit

Shares are computed against **total supply** when it is supplied,
otherwise against the **listed total**, and the output says which
(`basis`). This matters because explorer holder pages are partial: a
top-100 list covering 5% of supply, treated as if it were the whole
supply, understates nothing and overstates every share twenty-fold.
With total supply given, the tool also reports `coverage` (how much of
supply the list accounts for), flags HHI as a lower bound when the list
is partial, and returns `nakamoto: null` when the listed holders cannot
reach the threshold at all — instead of inventing a number.

Other traps handled explicitly:

- Duplicate labels are merged before ranking: the same wallet split
  across export rows is one holder, not two smaller ones.
- Excluded labels (burn address, LP pool, vesting contract) are removed
  from the metrics but their total is reported, so an exclusion can
  never quietly flatter the result. Excluding a label that is not in
  the list is a refusal, not a silent no-op.
- Zero balances are counted and reported, never ranked.
- A listed total above total supply, negative balances, grouped
  numbers like `1,000` (ambiguous across locales), and float inputs
  all refuse with a stable error code. No honest number, no number.

## Limits

- One address is treated as one holder. The tool cannot know that ten
  wallets belong to the same person, so every metric is a best case:
  real concentration is the same or worse.
- Balances are taken as given. The tool does not fetch them and cannot
  know whether the list is stale, or whether a "holder" is a contract
  holding funds for many users (an exchange wallet cuts the other way).
- Gini describes inequality inside the list only; on a partial list it
  says nothing about holders below the cut.
- The antitrust HHI bands (below 1,500 unconcentrated, above 1,800
  highly concentrated in the 2023 US Merger Guidelines) describe firm
  market shares. They are a reference point for reading the number,
  not a safety threshold for a token.

## Tests

```bash
python3 -m unittest -v
```

25 tests: the public DOJ worked example (30/30/20/20 shares give HHI
2,600), equal holders, single holder, partial-list basis and coverage,
duplicate merging, exclusions, zero balances, exact string/Decimal
inputs, every refusal code, and the CLI.

## Sources

Original implementation written for OMNI X on 2026-12-27. The metrics
are public, standard definitions, reimplemented here; no third-party
code or text was copied.

- US Department of Justice, "Herfindahl-Hirschman Index" — definition
  and the 30/30/20/20 worked example used as a test vector:
  https://www.justice.gov/atr/herfindahl-hirschman-index
  (accessed 2026-12-27)
- US DOJ & FTC, Merger Guidelines (2023), HHI concentration bands:
  https://www.ftc.gov/system/files/ftc_gov/pdf/2023_merger_guidelines_final_12.18.2023.pdf
  (accessed 2026-12-27)
- Srinivasan & Lee, "Quantifying Decentralization" (2017), origin of
  the Nakamoto coefficient, as cited in Jensen et al., "How
  Decentralized Is the Governance of Blockchain-Based Finance?":
  https://www.govacc.net/source/2102.10096v2 (accessed 2026-12-27)
