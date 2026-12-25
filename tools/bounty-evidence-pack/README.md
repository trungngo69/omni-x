# bounty-evidence-pack

Check a bounty or campaign submission pack before sending it: every claim
must be tied to evidence a reviewer can open, of the types the brief
requires.

Added 2026-12-25 as part of the OMNI X daily build. Original
implementation; the claim/evidence split is a generic submission-review
pattern, no external code reused.

## Why

Submissions get rejected for boring reasons: a claim with nothing
attached, a placeholder link left in the form, a screenshot that is
actually a rendered card with real numbers on it, the same screenshot
pasted under two different claims, or evidence captured before the work
it is meant to prove. This checker refuses all of those before the pack
leaves your hands.

It does not fetch links or open files. It checks the pack is internally
complete and honest about what each item is. A human still opens the
evidence before submitting.

## Pack format

```json
{
  "claims": [
    {
      "id": "post-1",
      "claim": "Published the launch post",
      "date": "2026-12-24",
      "requires": ["link", "screenshot"],
      "evidence": [
        {"type": "link", "url": "https://x.com/example/status/123",
         "captured": "2026-12-24"},
        {"type": "screenshot", "path": "evidence/post-1.png",
         "source": "real_capture", "captured": "2026-12-24"}
      ]
    },
    {
      "id": "stake-1",
      "claim": "Staked in the pool",
      "requires": ["transaction"],
      "evidence": [
        {"type": "transaction", "chain": "bsc",
         "tx_hash": "0x<64 hex characters>"}
      ]
    }
  ]
}
```

Evidence types:

- `link`: a public `https` URL. Localhost and plain `http` are refused.
- `screenshot`: an image path (`.png`, `.jpg`, `.jpeg`, `.webp`) with
  `"source": "real_capture"`. Anything else, including a rendered or
  generated card, is refused. An optional `sha256` pins the exact file.
- `transaction`: `0x` plus 64 hex characters, with the `chain` named.

## Rules enforced

- Every claim has evidence, including each type in its `requires` list.
- No placeholder locators (`TODO`, `example.com`, `<your-link>`, ...).
- The same link, screenshot or transaction cannot back two claims.
- `captured` dates are real `YYYY-MM-DD`, not in the future, and not
  before the claim's own `date`.
- Claim ids are present and unique.

## Usage

```bash
python3 bounty_evidence_pack.py pack.json
# READY            (exit 0)
# NOT_READY        (exit 1, one problem per line with a stable code)
```

## Tests

```bash
python3 -m unittest -v
```
