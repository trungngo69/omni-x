# constant-product-exit

Estimate what a sale into a constant-product (x · y = k) pool actually
returns, before signing anything. Added 2026-12-26.

A quoted pool "price" is the spot price of the next infinitesimal unit.
A real sale moves the pool along its curve, so the average execution price
is always worse than spot, and the gap grows with trade size relative to
reserves. This tool makes that gap explicit and splits it into the part
caused by the pool fee and the part caused by limited depth.

## Usage

```bash
python3 constant_product_exit.py \
  --reserve-token 1000000 \
  --reserve-quote 500 \
  --amount-in 20000 \
  --fee-bps 30 \
  --slippage-tolerance-bps 100 \
  --max-impact-bps 200
```

Output is JSON: expected `amount_out`, `spot_price`, `execution_price`,
total / fee-only / curve-only price impact in percent, `min_out` for the
given slippage tolerance, the sale as a share of the token reserve, plain
warnings for large sales, and (with `--max-impact-bps`) the largest sale
that stays within that total impact cap.

As a library:

```python
from constant_product_exit import estimate_exit, max_amount_for_impact

est = estimate_exit(1_000_000, 500, 20_000, fee_bps=30,
                    slippage_tolerance_bps=100)
print(est.amount_out, est.impact_total, est.min_out)

biggest = max_amount_for_impact(1_000_000, 200, fee_bps=30)  # 2% cap
```

All arithmetic is exact (`fractions.Fraction`). Inputs may be `int`, `str`
or `Decimal`; `float` is refused on purpose so binary rounding never
sneaks into a money calculation.

## The maths

With token reserve `R`, quote reserve `Q`, amount sold `a` and fee
fraction `f` taken from the input:

- effective input: `a·(1 − f)`
- output: `Q · a(1 − f) / (R + a(1 − f))`
- spot price: `Q / R`; execution price: `output / a`
- total impact: `1 − execution / spot`
- curve-only impact is the same calculation with `f = 0`; the remainder
  of the total is attributed to the fee.

Inverting for a maximum total impact `p` gives the largest allowed sale
`a = R(p − f) / ((1 − p)(1 − f))`. If `p ≤ f`, the fee alone already
meets or exceeds the cap, so no positive sale qualifies and the tool
refuses with code `CAP_BELOW_FEE` instead of returning a misleading
number. Other refusals (`FLOAT_INPUT`, `NOT_POSITIVE`, `FEE_TOO_HIGH`,
`BAD_CAP`, …) follow the same rule: no honest estimate, no number.

## Limits

- Single pool, single hop. No routing or splitting across pools.
- Reserves are taken as given. The tool does not fetch them and cannot
  know whether they are stale or about to change.
- No gas, no MEV/sandwich risk, and no transfer taxes or rebasing tokens:
  a transfer tax breaks the reserve accounting assumed here.
- The fee is modelled as taken from the input, matching the classic
  constant-product AMM design. Pools that charge differently need a
  different formula.

## Tests

```bash
python3 -m unittest -v
```

24 tests: curve formula, fee handling, impact split, the dust-sale limit
(impact → fee), min-out, warnings, exact string/Decimal inputs, every
refusal code, and a round-trip proving `max_amount_for_impact` lands
exactly on the requested cap.

## Sources

Original implementation written for OMNI X on 2026-12-26. The
constant-product model and fee-on-input convention are the public design
documented by Uniswap:

- Uniswap v2 whitepaper and docs, "How Uniswap works" /
  constant product formula — https://docs.uniswap.org/contracts/v2/concepts/protocol-overview/how-uniswap-works
  (accessed 2026-12-26)

No third-party code or text was copied; only the published mathematical
model was reimplemented.
