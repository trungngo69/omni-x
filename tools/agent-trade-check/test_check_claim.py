#!/usr/bin/env python3
"""Tests for check_claim.py (v2, 2026-12-18)."""

import unittest
from datetime import date

from check_claim import check_claim, inclusive_days, ratio, reconciles


class TestRatio(unittest.TestCase):
    def test_plain_ratio(self):
        self.assertEqual(ratio(200, 100), 2.0)

    def test_zero_claim_with_nonzero_implied_is_infinite(self):
        self.assertEqual(ratio(10, 0), float("inf"))

    def test_both_zero_reconciles(self):
        self.assertEqual(ratio(0, 0), 1.0)

    def test_band_edges(self):
        self.assertTrue(reconciles(0.8))
        self.assertTrue(reconciles(1.25))
        self.assertFalse(reconciles(0.79))
        self.assertFalse(reconciles(1.26))


class TestInclusiveDays(unittest.TestCase):
    def test_same_day_is_one(self):
        self.assertEqual(inclusive_days(date(2026, 12, 1), date(2026, 12, 1)), 1)

    def test_ten_day_range(self):
        self.assertEqual(
            inclusive_days(date(2026, 12, 1), date(2026, 12, 10)), 10
        )

    def test_end_before_start_raises(self):
        with self.assertRaises(ValueError):
            inclusive_days(date(2026, 12, 10), date(2026, 12, 1))


class TestCheckClaim(unittest.TestCase):
    def test_original_viral_claim_does_not_reconcile(self):
        # 13 markets/hour at $839 average implies ~$261k/day, not $3,621.
        result = check_claim(13, 839, 3621)
        self.assertEqual(result["verdict"], "DOES_NOT_RECONCILE")
        self.assertFalse(result["checks"]["daily_profit"]["ok"])

    def test_consistent_daily_claim_reconciles(self):
        result = check_claim(2, 50, 2400)
        self.assertEqual(result["verdict"], "RECONCILES")

    def test_full_track_record_reconciles(self):
        result = check_claim(
            2,
            50,
            2400,
            start=date(2026, 12, 1),
            end=date(2026, 12, 10),
            total_trades=480,
            total_profit=24000,
        )
        self.assertEqual(result["days"], 10)
        self.assertEqual(result["verdict"], "RECONCILES")
        for name in (
            "daily_profit",
            "trades_per_day",
            "total_trades",
            "total_profit",
            "avg_profit",
        ):
            self.assertTrue(result["checks"][name]["ok"], name)

    def test_trades_per_day_mismatch_is_flagged(self):
        # Daily profit math is fine, but 48 trades in 10 days is not
        # 2 trades per hour.
        result = check_claim(
            2,
            50,
            2400,
            start=date(2026, 12, 1),
            end=date(2026, 12, 10),
            total_trades=48,
        )
        self.assertEqual(result["verdict"], "DOES_NOT_RECONCILE")
        self.assertFalse(result["checks"]["trades_per_day"]["ok"])
        self.assertTrue(result["checks"]["daily_profit"]["ok"])

    def test_total_profit_mismatch_is_flagged(self):
        result = check_claim(
            2,
            50,
            2400,
            start=date(2026, 12, 1),
            end=date(2026, 12, 10),
            total_profit=240000,
        )
        self.assertFalse(result["checks"]["total_profit"]["ok"])

    def test_avg_profit_mismatch_is_flagged(self):
        # $24,000 over 480 trades is $50 each, not the claimed $500.
        result = check_claim(
            2, 500, 24000, total_trades=480, total_profit=24000
        )
        self.assertFalse(result["checks"]["avg_profit"]["ok"])

    def test_one_date_without_the_other_raises(self):
        with self.assertRaises(ValueError):
            check_claim(2, 50, 2400, start=date(2026, 12, 1))

    def test_zero_trades_with_profit_raises(self):
        with self.assertRaises(ValueError):
            check_claim(2, 50, 2400, total_trades=0, total_profit=100)


if __name__ == "__main__":
    unittest.main()
