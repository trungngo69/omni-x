"""Tests for mint_progress_scale. Run: python3 -m unittest -v"""

import unittest

from mint_progress_scale import interpret, parse_per_mint, parse_raw

E18 = 10 ** 18


class RawCountTests(unittest.TestCase):
    def test_plain_nft_total_supply_is_raw(self):
        # 9425 minted of a 10000 cap; the scaled reading is not a
        # whole number, so raw is the only scale that fits.
        result = interpret(9425, previous=9400, cap=10000)
        self.assertEqual(result["verdict"], "CHOSEN")
        self.assertEqual(result["scale"], "raw")
        self.assertEqual(result["count"], 9425)

    def test_raw_above_cap_is_refused(self):
        result = interpret(12000, previous=9400, cap=10000)
        self.assertEqual(result["verdict"], "NO_MATCH")
        self.assertIsNone(result["count"])


class ScaledTests(unittest.TestCase):
    def test_token_amount_divides_by_decimals(self):
        result = interpret(9425 * E18, previous=9400, cap=10000)
        self.assertEqual(result["verdict"], "CHOSEN")
        self.assertEqual(result["scale"], "scaled")
        self.assertEqual(result["count"], 9425)

    def test_non_whole_scaled_amount_is_not_a_count(self):
        # Half a token past a whole count: at scaled scale this is
        # not a mint count, and raw blows through the cap.
        result = interpret(9425 * E18 + E18 // 2, cap=10000)
        self.assertEqual(result["verdict"], "NO_MATCH")

    def test_other_decimals(self):
        result = interpret(9425 * 10 ** 6, cap=10000, decimals=6)
        self.assertEqual(result["scale"], "scaled")
        self.assertEqual(result["count"], 9425)


class PerMintTests(unittest.TestCase):
    def test_per_mint_divisor(self):
        # Each mint issues 400000 tokens; 250 mints so far.
        raw = 250 * 400000 * E18
        result = interpret(raw, previous=240, cap=1000, per_mint=400000)
        self.assertEqual(result["verdict"], "CHOSEN")
        self.assertEqual(result["scale"], "per_mint")
        self.assertEqual(result["count"], 250)

    def test_grouped_per_mint_both_conventions(self):
        self.assertEqual(parse_per_mint("400000"), 400000)
        self.assertEqual(parse_per_mint("400,000"), 400000)
        # The trap: a float parse reads this as 400.
        self.assertEqual(parse_per_mint("400.000"), 400000)
        self.assertEqual(parse_per_mint("1.000.000"), 1000000)

    def test_ambiguous_per_mint_refused(self):
        for bad in ("400.5", "400,5", "40.00", "", "0", "-5"):
            with self.assertRaises(ValueError, msg=bad):
                parse_per_mint(bad)


class RefusalTests(unittest.TestCase):
    def test_zero_is_zero_at_every_scale(self):
        result = interpret(0, previous=0, cap=10000, per_mint=400000)
        self.assertEqual(result["verdict"], "CHOSEN")
        self.assertEqual(result["count"], 0)
        self.assertIsNone(result["scale"])

    def test_ambiguous_without_facts(self):
        # 1000000 is a whole count raw and, with 6 decimals, scaled.
        result = interpret(1000000, decimals=6)
        self.assertEqual(result["verdict"], "AMBIGUOUS")
        self.assertIsNone(result["count"])

    def test_previous_count_breaks_the_tie(self):
        result = interpret(1000000, previous=1, decimals=6)
        self.assertEqual(result["verdict"], "CHOSEN")
        self.assertEqual(result["scale"], "scaled")
        self.assertEqual(result["count"], 1)

    def test_backwards_progress_is_refused(self):
        result = interpret(9000, previous=9400, cap=10000)
        self.assertEqual(result["verdict"], "NO_MATCH")

    def test_big_jump_is_not_silently_rescaled(self):
        # Previous 100, now a raw 100000 with no cap: raw fits the
        # hard facts but is nowhere near the series, and scaled is
        # not whole, so raw is the only candidate and is chosen.
        # With a cap that raw breaks, nothing fits and it refuses
        # instead of inventing a scale.
        result = interpret(100000, previous=100, cap=10000)
        self.assertEqual(result["verdict"], "NO_MATCH")


class ParseRawTests(unittest.TestCase):
    def test_decimal_and_hex(self):
        self.assertEqual(parse_raw("9425"), 9425)
        self.assertEqual(parse_raw("0x24d1"), 9425)
        self.assertEqual(parse_raw(" 9425 "), 9425)

    def test_display_forms_refused(self):
        for bad in ("9,425", "9.425", "9425.0", "", "abc", "-1"):
            with self.assertRaises(ValueError, msg=bad):
                parse_raw(bad)


if __name__ == "__main__":
    unittest.main()
