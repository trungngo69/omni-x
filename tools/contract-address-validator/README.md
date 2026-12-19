# contract-address-validator

Refuse a bad EVM contract address before anyone acts on it.

Added 2026-12-19. An address copied from a chat, a post, or a
truncated explorer view is often shortened with an ellipsis,
assembled from a remembered prefix, or mistyped by one character.
All three still look like addresses. This tool rejects the first
two outright and uses the EIP-55 mixed-case checksum to catch the
third.

## Usage

```bash
python3 contract_address_validator.py \
    0x5aAeb6053F3E94C9b9A09f33669435E7Ef1BeAed \
    0x5aAe...BeAed
```

```text
0x5aAeb6053F3E94C9b9A09f33669435E7Ef1BeAed -> VALID_CHECKSUMMED
  checksummed: 0x5aAeb6053F3E94C9b9A09f33669435E7Ef1BeAed
0x5aAe...BeAed -> INVALID
  problem: contains an ellipsis: this is a truncated display form, not a full address; never reconstruct the missing middle
```

Exit code is 0 only when every address is valid, 1 when any is
`INVALID`. Add `--json` for one JSON object per address.

## Verdicts

- `VALID_CHECKSUMMED`: exactly 40 hex characters, mixed case, and
  the case pattern matches the EIP-55 checksum.
- `VALID_NO_CHECKSUM`: exactly 40 hex characters in a single case.
  Well-formed, but a one-character typo is undetectable, so compare
  it against the source character by character.
- `INVALID`: empty, ellipsis-truncated, fragments joined by
  whitespace, wrong length (a 64-hex transaction hash gets its own
  hint), non-hex characters, or a checksum mismatch.

On a checksum mismatch the tool prints the expected checksummed
form for diagnosis only. Do not edit the string to match it:
re-copy the address from its source, because auto-fixing a typo
can bless a different address entirely. The same rule applies to
truncated forms: never reconstruct the missing middle from a
prefix and suffix you remember.

## Limits

- Format and checksum only. A valid checksum proves the string was
  copied exactly as generated; it says nothing about who controls
  the address, whether a contract lives there, or whether it is
  safe to interact with. Verify the source and the contract
  separately.
- EIP-55 only. Chains that mix a chain id into the checksum
  (EIP-1191) will read as a mismatch here.
- No wallet interaction, no network calls, standard library only.
  Keccak-256 is implemented in pure Python in the tool because
  `hashlib.sha3_256` is the NIST variant, a different hash.

## Source

Checksum pattern and public test vectors: EIP-55 (ERC-55),
"Mixed-case checksum address encoding",
https://eips.ethereum.org/EIPS/eip-55, checked 2026-12-19.
Implementation here is original; no code was copied from the spec
page.

## Tests

```bash
python3 -m unittest test_contract_address_validator -v
```

13 tests: Keccak-256 empty-input vector, all eight EIP-55 public
test cases, a one-character case flip, and refusal cases for
ellipsis truncation, prefix-only copies, transaction-hash length,
non-hex input, joined fragments, and the zero address.
