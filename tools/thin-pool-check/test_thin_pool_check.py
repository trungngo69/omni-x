#!/usr/bin/env python3
"""Tests for thin_pool_check. Run: python3 -m unittest test_thin_pool_check"""

import unittest

from thin_pool_check import assess, main


class AssessTests(unittest.TestCase):
    def test_public_worked_example_2026_12_14(self):
        # Public numbers posted 2026-12-14: bag $10,228, main pool
        # $82,929.88, top-10 holders 54.8%. Bag is 12.3% of the pool.
        bag_pct, verdict, reasons = assess(82929.88, 10228, 54.8)
        self.assertAlmostEqual(bag_pct, 12.3, places=1)
        self.assertEqual(verdict, "THIN")
        self.assertEqual(len(reasons), 2)

    def test_small_bag_diverse_holders_is_ok(self):
        bag_pct, verdict, _ = assess(500_000, 2_500, 18.0)
        self.assertAlmostEqual(bag_pct, 0.5, places=2)
        self.assertEqual(verdict, "OK")

    def test_mid_bag_is_caution(self):
        _, verdict, _ = assess(100_000, 7_000, 20.0)
        self.assertEqual(verdict, "CAUTION")

    def test_concentration_alone_can_make_thin(self):
        _, verdict, _ = assess(1_000_000, 1_000, 62.0)
        self.assertEqual(verdict, "THIN")

    def test_boundary_bag_exactly_ten_percent_is_thin(self):
        _, verdict, _ = assess(100_000, 10_000, 10.0)
        self.assertEqual(verdict, "THIN")

    def test_invalid_inputs_raise(self):
        with self.assertRaises(ValueError):
            assess(0, 100, 10)
        with self.assertRaises(ValueError):
            assess(1000, -1, 10)
        with self.assertRaises(ValueError):
            assess(1000, 100, 101)

    def test_cli_exit_codes(self):
        self.assertEqual(
            main(["--pool", "82929.88", "--bag", "10228", "--top10", "54.8"]), 1
        )
        self.assertEqual(
            main(["--pool", "500000", "--bag", "2500", "--top10", "18"]), 0
        )
        self.assertEqual(
            main(["--pool", "0", "--bag", "1", "--top10", "1"]), 2
        )


if __name__ == "__main__":
    unittest.main()
