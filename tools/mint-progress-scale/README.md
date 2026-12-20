# mint-progress-scale

Pin down the scale of a mint-progress getter before recording the
count.

Added 2026-12-20. A progress value read from a contract comes in
three shapes that look identical on the wire:

- `raw`: the count itself, as an NFT `totalSupply()` normally
  returns it. `9425` means 9425 minted.
- `scaled`: a token amount, so the count is `raw / 10**decimals`.
  `9425 * 10**18` means 9425 whole tokens.
- `per_mint`: each mint issues a fixed amount, so the count is
  `raw / (per_mint * 10**decimals)`. A getter documented as
  `totalSupply() / 400000` estimates mints this way.

Choosing the wrong shape is not a rounding error. The recorded
count lands a factor of `10**18` or more away from reality, and
every later judgement built on it (how full is the mint, is it
about to sell out, did anything move since the last check) is
wrong with it.

## Usage

```bash
python3 mint_progress_scale.py --raw 9425 --previous 9400 --cap 10000
python3 mint_progress_scale.py \
    --raw 100000000000000000000000000 \
    --previous 240 --cap 1000 --per-mint 400.000
```

```text
CHOSEN: count=9425 scale=raw
  only one scale fits
  raw: count=9425
  scaled: count=377/40000000000000000 rejected: not a whole number of mints at this scale (remainder 9425 of divisor 1000000000000000000)
```

```text
CHOSEN: count=250 scale=per_mint
  only one scale fits
  raw: count=100000000000000000000000000 rejected: count 100000000000000000000000000 exceeds cap 1000
  scaled: count=100000000 rejected: count 100000000 exceeds cap 1000
  per_mint: count=250
```

Exit code is 0 only on `CHOSEN`, 1 on a refusal, 2 on bad input.
Add `--json` for a machine-readable verdict with every candidate
and the reason each rejected scale was rejected.

## Verdicts

- `CHOSEN`: exactly one scale is a whole number of mints and fits
  the facts supplied (previous count, cap), or the previous count
  singles one candidate out from several that fit. Raw `0` is
  chosen as count 0 with the scale left undetermined, because
  every scale agrees on the count.
- `AMBIGUOUS`: more than one scale fits. Supply the previous
  count, the cap, or the per-mint amount. Do not pick one.
- `NO_MATCH`: no scale fits. The read, the previous count, or the
  cap is wrong somewhere. Re-read the getter; do not record a
  count and do not invent a fourth scale to make it fit.

A refusal is a correct answer here. Writing down a count at the
wrong scale is the failure this tool exists to prevent.

## The grouped-number trap

Per-mint amounts are written for humans, grouped in either
convention: `400,000` and `400.000` both mean four hundred
thousand. A naive float parse reads the second as `400`, shrinking
the divisor a thousandfold and inflating the mint count by the
same factor, with no error anywhere. `--per-mint` therefore
accepts a separator only when every group after the first has
exactly three digits, which is what makes it a thousands
separator rather than a decimal point, and refuses forms like
`400.5` outright.

Raw values get the opposite treatment: grouped or decimal-point
forms are refused, because a separator in a machine-read number
usually means a display string was copied, and display strings
round. Decimal and `0x` hex are accepted.

## Limits

- The tool decides between the three shapes above; it cannot
  discover a shape it was not told about. If a getter returns
  basis points, a percentage, or remaining supply instead of
  minted supply, that is a different question and the verdicts
  here do not apply.
- `previous` is trusted. A previous count recorded at the wrong
  scale will pull the verdict to that same wrong scale, which is
  why the cap check matters as an independent fact.
- Exactness is required: a scaled or per-mint reading that is not
  a whole number of mints is rejected, not rounded. If a contract
  genuinely issues fractional amounts per mint, model that before
  using this tool.
- No network calls, no wallet interaction, standard library only.

## Source

`decimals` semantics (divide the token amount by `10**decimals`
for the user representation) and `totalSupply` as the total token
supply: ERC-20 (EIP-20), "Token Standard",
https://eips.ethereum.org/EIPS/eip-20, checked 2026-12-20. The
specification is released under CC0. Implementation here is
original; no code was copied from the spec page.

## Tests

```bash
python3 -m unittest test_mint_progress_scale -v
```

15 tests: raw NFT supply, scaled amounts at 18 and 6 decimals,
the per-mint divisor, both grouped-number conventions and the
ambiguous forms refused, zero, ambiguity with and without a
previous count to break the tie, backwards progress, a jump that
must not be silently rescaled, and raw parsing in decimal and hex
with display forms refused.
