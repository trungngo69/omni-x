"""Tests for contract_address_validator.

Checksum vectors are the public test cases from EIP-55
(https://eips.ethereum.org/EIPS/eip-55, checked 2026-12-19).
Run: python3 -m unittest test_contract_address_validator -v
"""

import unittest

from contract_address_validator import keccak256, to_checksummed, validate

# EIP-55 "Normal" test cases: already in checksummed form.
CHECKSUMMED = [
    "0x5aAeb6053F3E94C9b9A09f33669435E7Ef1BeAed",
    "0xfB6916095ca1df60bB79Ce92cE3Ea74c37c5d359",
    "0xdbF03B407c01E7cD3CBea99509d93f8DDDC8C6FB",
    "0xD1220A0cf47c7B9Be7A2E6BA89F429762e7b9aDb",
]
# EIP-55 all-lower and all-caps cases: valid, but no checksum.
SINGLE_CASE = [
    "0xde709f2102306220921060314715629080e2fb77",
    "0x27b1fdb04752bbc536007a920d24acb045561c26",
    "0x52908400098527886E0F7030069857D2E4169EE7",
    "0x8617E340B3D01FA5F11F306F4090FD50E238070D",
]


class KeccakTests(unittest.TestCase):
    def test_empty_input_vector(self):
        self.assertEqual(
            keccak256(b"").hex(),
            "c5d2460186f7233c927e7db2dcc703c0e500b653ca82273b7bfad8045d85a470",
        )

    def test_not_nist_sha3(self):
        # hashlib.sha3_256(b"") starts a7ffc6f8; Keccak must differ.
        self.assertNotEqual(keccak256(b"").hex()[:8], "a7ffc6f8")


class ChecksumTests(unittest.TestCase):
    def test_eip55_vectors_round_trip(self):
        for address in CHECKSUMMED:
            with self.subTest(address=address):
                self.assertEqual(to_checksummed(address[2:]), address)
                self.assertEqual(validate(address)["verdict"],
                                 "VALID_CHECKSUMMED")

    def test_single_case_is_valid_without_checksum(self):
        for address in SINGLE_CASE:
            with self.subTest(address=address):
                result = validate(address)
                self.assertEqual(result["verdict"], "VALID_NO_CHECKSUM")
                self.assertIsNotNone(result["checksummed"])

    def test_one_case_flip_breaks_checksum(self):
        broken = "0x5aAeb6053F3E94C9b9A09f33669435E7Ef1BeAeD"
        result = validate(broken)
        self.assertEqual(result["verdict"], "INVALID")
        self.assertIn("checksum mismatch", result["problems"][0])

    def test_missing_prefix_warns_but_validates(self):
        result = validate(CHECKSUMMED[0][2:])
        self.assertEqual(result["verdict"], "VALID_CHECKSUMMED")
        self.assertTrue(any("missing 0x" in w for w in result["warnings"]))


class RefusalTests(unittest.TestCase):
    def test_ellipsis_truncation_refused(self):
        for text in ("0x5aAe...BeAed", "0x5aAe\u2026BeAed"):
            with self.subTest(text=text):
                result = validate(text)
                self.assertEqual(result["verdict"], "INVALID")
                self.assertIn("ellipsis", result["problems"][0])

    def test_prefix_only_refused(self):
        result = validate("0x5aAeb605")
        self.assertEqual(result["verdict"], "INVALID")
        self.assertIn("expected exactly 40", result["problems"][0])

    def test_transaction_hash_length_refused(self):
        result = validate("0x" + "ab" * 32)
        self.assertEqual(result["verdict"], "INVALID")
        self.assertIn("transaction hash", result["problems"][0])

    def test_non_hex_refused(self):
        result = validate("0x" + "g" * 40)
        self.assertEqual(result["verdict"], "INVALID")
        self.assertIn("non-hex", result["problems"][0])

    def test_joined_fragments_refused(self):
        result = validate("0x5aAeb6053F3E94C9b9A0 9f33669435E7Ef1BeAed")
        self.assertEqual(result["verdict"], "INVALID")
        self.assertIn("internal whitespace", result["problems"][0])

    def test_empty_refused(self):
        self.assertEqual(validate("  ")["verdict"], "INVALID")

    def test_zero_address_warns(self):
        result = validate("0x" + "0" * 40)
        self.assertEqual(result["verdict"], "VALID_NO_CHECKSUM")
        self.assertTrue(any("zero address" in w
                            for w in result["warnings"]))


if __name__ == "__main__":
    unittest.main()
