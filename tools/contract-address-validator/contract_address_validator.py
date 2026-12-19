#!/usr/bin/env python3
"""Validate an EVM contract address before anyone acts on it.

Built 2026-12-19 for OMNI X. Original implementation; the checksum
pattern and its public test vectors follow EIP-55 (ERC-55),
https://eips.ethereum.org/EIPS/eip-55 (checked 2026-12-19). No code
was copied from that page.

Why this exists: an address pasted from a chat, a post, or a truncated
explorer view is often shortened with an ellipsis, assembled from a
remembered prefix, or mistyped by one character. All three still
*look* like addresses. This tool refuses the first two outright and
uses the EIP-55 mixed-case checksum to catch the third.

No wallet interaction, no network calls, standard library only.
Keccak-256 is implemented here in pure Python because hashlib's
sha3_256 is the NIST variant, which is a different hash.
"""

from __future__ import annotations

import argparse
import json
import re
import sys

MASK64 = (1 << 64) - 1

# Keccak-f[1600] round constants and rotation offsets (algorithm
# constants from the Keccak specification, FIPS 202 family).
_ROUND_CONSTANTS = [
    0x0000000000000001, 0x0000000000008082, 0x800000000000808A,
    0x8000000080008000, 0x000000000000808B, 0x0000000080000001,
    0x8000000080008081, 0x8000000000008009, 0x000000000000008A,
    0x0000000000000088, 0x0000000080008009, 0x000000008000000A,
    0x000000008000808B, 0x800000000000008B, 0x8000000000008089,
    0x8000000000008003, 0x8000000000008002, 0x8000000000000080,
    0x000000000000800A, 0x800000008000000A, 0x8000000080008081,
    0x8000000000008080, 0x0000000080000001, 0x8000000080008008,
]
_ROTATION = [
    [0, 36, 3, 41, 18],
    [1, 44, 10, 45, 2],
    [62, 6, 43, 15, 61],
    [28, 55, 25, 21, 56],
    [27, 20, 39, 8, 14],
]

_HEX40 = re.compile(r"^[0-9a-fA-F]{40}$")
_ELLIPSIS = ("...", "..", "\u2026")


def _rotl(value: int, shift: int) -> int:
    if shift == 0:
        return value & MASK64
    return ((value << shift) | (value >> (64 - shift))) & MASK64


def _keccak_f1600(state: list[int]) -> None:
    for rc in _ROUND_CONSTANTS:
        # Theta
        columns = [
            state[x] ^ state[x + 5] ^ state[x + 10] ^ state[x + 15]
            ^ state[x + 20]
            for x in range(5)
        ]
        for x in range(5):
            delta = columns[(x - 1) % 5] ^ _rotl(columns[(x + 1) % 5], 1)
            for y in range(5):
                state[x + 5 * y] ^= delta
        # Rho and Pi
        moved = [0] * 25
        for x in range(5):
            for y in range(5):
                moved[y + 5 * ((2 * x + 3 * y) % 5)] = _rotl(
                    state[x + 5 * y], _ROTATION[x][y]
                )
        # Chi
        for y in range(5):
            row = moved[5 * y:5 * y + 5]
            for x in range(5):
                state[x + 5 * y] = (
                    row[x] ^ ((~row[(x + 1) % 5]) & row[(x + 2) % 5])
                ) & MASK64
        # Iota
        state[0] ^= rc


def keccak256(data: bytes) -> bytes:
    """Keccak-256 (original Keccak padding, not NIST SHA3-256)."""
    rate = 136  # bytes, for a 256-bit output
    padded = bytearray(data)
    padded.append(0x01)
    while len(padded) % rate != rate - 1:
        padded.append(0x00)
    padded.append(0x80)

    state = [0] * 25
    for block_start in range(0, len(padded), rate):
        block = padded[block_start:block_start + rate]
        for lane in range(rate // 8):
            state[lane] ^= int.from_bytes(
                block[8 * lane:8 * lane + 8], "little"
            )
        _keccak_f1600(state)
    return b"".join(
        state[lane].to_bytes(8, "little") for lane in range(4)
    )


def to_checksummed(body40: str) -> str:
    """EIP-55 mixed-case form of a 40-hex-character address body."""
    lower = body40.lower()
    digest = keccak256(lower.encode("ascii")).hex()
    out = []
    for char, nibble in zip(lower, digest):
        if char in "abcdef" and int(nibble, 16) >= 8:
            out.append(char.upper())
        else:
            out.append(char)
    return "0x" + "".join(out)


def validate(raw: str) -> dict:
    """Return a verdict dict for one candidate address string.

    Verdicts: VALID_CHECKSUMMED, VALID_NO_CHECKSUM, INVALID.
    A checksummed form is always included when the input is a full
    40-hex body, but on a checksum mismatch it is diagnostic only:
    re-copy the address from its source, never auto-fix a typo,
    because the "fix" could bless a different address entirely.
    """
    result = {
        "input": raw,
        "verdict": "INVALID",
        "checksummed": None,
        "problems": [],
        "warnings": [],
    }
    text = raw.strip()
    if text != raw:
        result["warnings"].append("surrounding whitespace was stripped")
    if not text:
        result["problems"].append("empty input")
        return result
    if any(mark in text for mark in _ELLIPSIS):
        result["problems"].append(
            "contains an ellipsis: this is a truncated display form, "
            "not a full address; never reconstruct the missing middle"
        )
        return result
    if any(ch.isspace() for ch in text):
        result["problems"].append(
            "contains internal whitespace: likely two fragments joined "
            "by hand; re-copy the whole address from one source"
        )
        return result

    body = text
    if text[:2] in ("0x", "0X"):
        if text[:2] == "0X":
            result["warnings"].append("prefix is 0X, conventional form is 0x")
        body = text[2:]
    else:
        result["warnings"].append("missing 0x prefix")

    if len(body) != 40:
        hint = ""
        if len(body) == 64:
            hint = " (64 hex chars looks like a transaction hash)"
        elif len(body) < 40:
            hint = " (short: truncated or prefix-only copy)"
        result["problems"].append(
            f"address body is {len(body)} characters, expected exactly "
            f"40 hex characters{hint}"
        )
        return result
    bad = sorted({ch for ch in body if ch not in
                  "0123456789abcdefABCDEF"})
    if bad:
        result["problems"].append(
            "non-hex characters present: " + " ".join(repr(c) for c in bad)
        )
        return result

    checksummed = to_checksummed(body)
    result["checksummed"] = checksummed
    if int(body, 16) == 0:
        result["warnings"].append(
            "this is the zero address; it is well-formed but almost "
            "never a real contract"
        )

    letters = [ch for ch in body if ch in "abcdefABCDEF"]
    mixed_case = any(ch.islower() for ch in letters) and any(
        ch.isupper() for ch in letters
    )
    if not mixed_case:
        result["verdict"] = "VALID_NO_CHECKSUM"
        result["warnings"].append(
            "single-case address carries no checksum, so a one-character "
            "typo cannot be detected; compare against the source"
        )
        return result
    if "0x" + body == checksummed:
        result["verdict"] = "VALID_CHECKSUMMED"
        return result

    result["problems"].append(
        "mixed-case checksum mismatch: at least one character differs "
        "from the checksummed form; re-copy from the source instead of "
        "editing this string"
    )
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Validate EVM contract addresses (format + EIP-55 "
                    "checksum). No wallet or network access."
    )
    parser.add_argument("addresses", nargs="+", help="candidate addresses")
    parser.add_argument("--json", action="store_true",
                        help="emit one JSON object per address")
    args = parser.parse_args(argv)

    exit_code = 0
    for raw in args.addresses:
        result = validate(raw)
        if result["verdict"] == "INVALID":
            exit_code = 1
        if args.json:
            print(json.dumps(result, ensure_ascii=False))
            continue
        print(f"{raw} -> {result['verdict']}")
        if result["checksummed"]:
            print(f"  checksummed: {result['checksummed']}")
        for problem in result["problems"]:
            print(f"  problem: {problem}")
        for warning in result["warnings"]:
            print(f"  warning: {warning}")
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
