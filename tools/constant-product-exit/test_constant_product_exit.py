#!/usr/bin/env python3
"""Tests for constant_product_exit. Run: python3 -m unittest -v"""

import unittest
from decimal import Decimal
from fractions import Fraction

from constant_product_exit import (
    Refusal,
    estimate_exit,
    max_amount_for_impact,
)


class EstimateExitTests(unittest.TestCase):
    def test_no_fee_matches_curve_formula(self):
        # R_token=1000, R_quote=2000, sell 100, no fee:
        # out = 2000*100/1100 = 2000/11
        est = estimate_exit(1000, 2000, 100, fee_bps=0)
        self.assertEqual(est.amount_out, Fraction(2000, 11))
        self.assertEqual(est.spot_price, Fraction(2))
        self.assertEqual(est.execution_price, Fraction(20, 11))

    def test_default_fee_is_applied_to_input(self):
        # fee 0.30%: effective input 100*0.997 = 99.7
        est = estimate_exit(1000, 2000, 100)
        expected = Fraction(2000) * Fraction(997, 10) / (
            1000 + Fraction(997, 10)
        )
        self.assertEqual(est.amount_out, expected)

    def test_execution_price_always_below_spot(self):
        for amount in (1, 10, 500, 5000):
            est = estimate_exit(1000, 3000, amount)
            self.assertLess(est.execution_price, est.spot_price)
            self.assertGreater(est.impact_total, 0)
            self.assertLess(est.impact_total, 1)

    def test_impact_grows_with_size(self):
        small = estimate_exit(1000, 1000, 10)
        large = estimate_exit(1000, 1000, 200)
        self.assertLess(small.impact_total, large.impact_total)

    def test_impact_split_adds_up(self):
        est = estimate_exit(1000, 1000, 100, fee_bps=30)
        self.assertEqual(
            est.impact_fee_only + est.impact_curve_only, est.impact_total
        )
        self.assertGreater(est.impact_fee_only, 0)
        self.assertGreater(est.impact_curve_only, 0)

    def test_no_fee_means_no_fee_impact(self):
        est = estimate_exit(1000, 1000, 100, fee_bps=0)
        self.assertEqual(est.impact_fee_only, 0)
        self.assertEqual(est.impact_curve_only, est.impact_total)

    def test_tiny_sale_impact_approaches_fee(self):
        # Selling a dust amount: curve impact ~0, total impact ~ fee.
        est = estimate_exit(10**9, 10**9, 1, fee_bps=30)
        self.assertLess(abs(est.impact_total - Fraction(30, 10000)), Fraction(1, 10**6))

    def test_min_out_from_tolerance(self):
        est = estimate_exit(1000, 1000, 100, slippage_tolerance_bps=100)
        self.assertEqual(est.min_out, est.amount_out * Fraction(99, 100))

    def test_min_out_absent_without_tolerance(self):
        self.assertIsNone(estimate_exit(1000, 1000, 100).min_out)

    def test_share_of_reserve(self):
        est = estimate_exit(1000, 1000, 250)
        self.assertEqual(est.share_of_token_reserve, Fraction(1, 4))

    def test_warnings_for_large_sale(self):
        est = estimate_exit(1000, 1000, 500)
        self.assertTrue(any("10%" in w for w in est.warnings))
        self.assertTrue(any("5%" in w for w in est.warnings))

    def test_no_warnings_for_small_sale(self):
        self.assertEqual(estimate_exit(100000, 100000, 10).warnings, [])

    def test_string_and_decimal_inputs_are_exact(self):
        a = estimate_exit("1000.5", "2000", "10.25", fee_bps="30")
        b = estimate_exit(Decimal("1000.5"), 2000, Decimal("10.25"))
        self.assertEqual(a.amount_out, b.amount_out)

    def test_as_dict_renders_decimal_strings(self):
        data = estimate_exit(1000, 2000, 100, fee_bps=0).as_dict()
        self.assertEqual(data["spot_price"], "2")
        self.assertTrue(data["amount_out"].startswith("181.8181"))
        self.assertIsNone(data["min_out"])


class RefusalTests(unittest.TestCase):
    def assert_refused(self, code, fn, *args, **kwargs):
        with self.assertRaises(Refusal) as ctx:
            fn(*args, **kwargs)
        self.assertEqual(ctx.exception.code, code)

    def test_float_input_refused(self):
        self.assert_refused("FLOAT_INPUT", estimate_exit, 1000.0, 1000, 10)

    def test_zero_and_negative_refused(self):
        self.assert_refused("NOT_POSITIVE", estimate_exit, 0, 1000, 10)
        self.assert_refused("NOT_POSITIVE", estimate_exit, 1000, -5, 10)
        self.assert_refused("NOT_POSITIVE", estimate_exit, 1000, 1000, 0)

    def test_bad_number_refused(self):
        self.assert_refused("BAD_NUMBER", estimate_exit, "1,000", 1000, 10)
        self.assert_refused("EMPTY_INPUT", estimate_exit, "  ", 1000, 10)

    def test_fee_bounds(self):
        self.assert_refused(
            "NEGATIVE_FEE", estimate_exit, 1000, 1000, 10, fee_bps=-1
        )
        self.assert_refused(
            "FEE_TOO_HIGH", estimate_exit, 1000, 1000, 10, fee_bps=10000
        )

    def test_tolerance_bounds(self):
        self.assert_refused(
            "BAD_TOLERANCE",
            estimate_exit,
            1000,
            1000,
            10,
            slippage_tolerance_bps=10000,
        )


class MaxAmountTests(unittest.TestCase):
    def test_round_trip_hits_the_cap_exactly(self):
        biggest = max_amount_for_impact(1000, 100, fee_bps=30)  # 1% cap
        est = estimate_exit(1000, 5000, biggest, fee_bps=30)
        self.assertEqual(est.impact_total, Fraction(100, 10000))

    def test_no_fee_cap(self):
        # p=10%, f=0: a = 1000*0.10/0.90 = 1000/9
        self.assertEqual(
            max_amount_for_impact(1000, 1000, fee_bps=0), Fraction(1000, 9)
        )

    def test_bigger_cap_allows_bigger_sale(self):
        self.assertLess(
            max_amount_for_impact(1000, 100), max_amount_for_impact(1000, 500)
        )

    def test_cap_at_or_below_fee_refused(self):
        for cap in (30, 10):
            with self.assertRaises(Refusal) as ctx:
                max_amount_for_impact(1000, cap, fee_bps=30)
            self.assertEqual(ctx.exception.code, "CAP_BELOW_FEE")

    def test_bad_cap_refused(self):
        for cap in (0, -5, 10000):
            with self.assertRaises(Refusal) as ctx:
                max_amount_for_impact(1000, cap)
            self.assertEqual(ctx.exception.code, "BAD_CAP")


if __name__ == "__main__":
    unittest.main()
