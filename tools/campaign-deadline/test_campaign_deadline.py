#!/usr/bin/env python3
"""Tests for campaign_deadline. Run: python3 -m unittest -v"""

import unittest
from datetime import datetime, timezone

from campaign_deadline import Refusal, parse_deadline, report


def bangkok(text, **kw):
    return parse_deadline(text, **kw).bangkok.strftime(
        "%Y-%m-%d %H:%M")


def refusal_code(text, **kw):
    try:
        parse_deadline(text, **kw)
    except Refusal as refusal:
        return refusal.code
    raise AssertionError(f"{text!r} converted instead of refusing")


class ConversionTests(unittest.TestCase):
    def test_iso_zulu(self):
        self.assertEqual(bangkok("2026-12-27T16:59:00Z"),
                         "2026-12-27 23:59")

    def test_iso_offset(self):
        self.assertEqual(bangkok("2026-12-27T23:59:00+08:00"),
                         "2026-12-27 22:59")

    def test_iso_negative_offset(self):
        self.assertEqual(bangkok("2026-12-27 11:59 -05:00"),
                         "2026-12-27 23:59")

    def test_us_pacific_winter_crosses_date(self):
        # 23:59 PST on Dec 27 is already Dec 28 in Bangkok.
        self.assertEqual(bangkok("Dec 27, 2026 11:59 PM PST"),
                         "2026-12-28 14:59")

    def test_us_eastern_summer_uses_daylight(self):
        # EDT is UTC-4 in July; a fixed -5 table would be an hour off.
        self.assertEqual(bangkok("Jul 15, 2026 12:00 PM EDT"),
                         "2026-07-15 23:00")

    def test_iana_name_in_text(self):
        self.assertEqual(
            bangkok("27 December 2026 23:59 America/New_York"),
            "2026-12-28 11:59")

    def test_dubai_gst(self):
        self.assertEqual(bangkok("Dec 27, 2026 23:59 GST"),
                         "2026-12-28 02:59")

    def test_bangkok_itself_ict(self):
        self.assertEqual(bangkok("Dec 27, 2026 23:59 ICT"),
                         "2026-12-27 23:59")

    def test_kathmandu_quarter_hour_offset(self):
        self.assertEqual(bangkok("Dec 27, 2026 23:59 NPT"),
                         "2026-12-28 01:14")

    def test_midnight_twelve_am(self):
        self.assertEqual(bangkok("Dec 28, 2026 12:00 AM UTC"),
                         "2026-12-28 07:00")

    def test_ordinal_and_at(self):
        self.assertEqual(bangkok("December 27th, 2026 at 11:59 PM UTC"),
                         "2026-12-28 06:59")

    def test_tz_supplied_when_text_has_none(self):
        self.assertEqual(
            bangkok("Dec 27, 2026 23:59", tz="Europe/London"),
            "2026-12-28 06:59")

    def test_tz_agreeing_with_text_is_fine(self):
        self.assertEqual(
            bangkok("Dec 27, 2026 23:59 PST",
                    tz="America/Los_Angeles"),
            "2026-12-28 14:59")

    def test_weekday_agreeing(self):
        # 2026-12-27 is a Sunday.
        self.assertEqual(bangkok("Sun Dec 27, 2026 23:59 UTC"),
                         "2026-12-28 06:59")


class RefusalTests(unittest.TestCase):
    def test_missing_timezone_refused(self):
        self.assertEqual(refusal_code("Dec 27, 2026 23:59"),
                         "MISSING_TIMEZONE")

    def test_iso_without_zone_refused(self):
        self.assertEqual(refusal_code("2026-12-27T23:59:00"),
                         "MISSING_TIMEZONE")

    def test_ambiguous_cst_refused(self):
        self.assertEqual(refusal_code("Dec 27, 2026 11:59 PM CST"),
                         "AMBIGUOUS_ABBREVIATION")

    def test_ambiguous_ist_refused(self):
        self.assertEqual(refusal_code("Dec 27, 2026 23:59 IST"),
                         "AMBIGUOUS_ABBREVIATION")

    def test_unknown_zone_refused(self):
        self.assertEqual(refusal_code("Dec 27, 2026 23:59 XYZ"),
                         "UNKNOWN_TIMEZONE")

    def test_date_only_refused(self):
        self.assertEqual(refusal_code("Dec 27, 2026"),
                         "MISSING_TIME")

    def test_weekday_mismatch_refused(self):
        # 2026-12-27 is a Sunday, not a Monday.
        self.assertEqual(
            refusal_code("Mon Dec 27, 2026 23:59 UTC"),
            "WEEKDAY_MISMATCH")

    def test_zone_conflict_refused(self):
        self.assertEqual(
            refusal_code("Dec 27, 2026 23:59 PST", tz="Asia/Tokyo"),
            "ZONE_CONFLICT")

    def test_nonexistent_spring_forward_refused(self):
        # US clocks jump 02:00 -> 03:00 on 2026-03-08.
        self.assertEqual(
            refusal_code("Mar 8, 2026 2:30 AM America/New_York"),
            "NONEXISTENT_LOCAL_TIME")

    def test_ambiguous_fall_back_refused_without_fold(self):
        # 01:30 happens twice on 2026-11-01 in New York.
        self.assertEqual(
            refusal_code("Nov 1, 2026 1:30 AM America/New_York"),
            "AMBIGUOUS_LOCAL_TIME")

    def test_fold_picks_a_side_one_hour_apart(self):
        first = bangkok("Nov 1, 2026 1:30 AM America/New_York",
                        fold=0)
        second = bangkok("Nov 1, 2026 1:30 AM America/New_York",
                         fold=1)
        self.assertEqual(first, "2026-11-01 12:30")
        self.assertEqual(second, "2026-11-01 13:30")

    def test_impossible_date_refused(self):
        self.assertEqual(refusal_code("Feb 30, 2026 23:59 UTC"),
                         "UNPARSEABLE")

    def test_garbage_refused(self):
        self.assertEqual(refusal_code("sometime next week"),
                         "UNPARSEABLE")

    def test_out_of_range_offset_refused(self):
        self.assertEqual(refusal_code("2026-12-27T23:59:00+15:00"),
                         "UNPARSEABLE")


class ReportTests(unittest.TestCase):
    def test_open_with_remaining_and_buffer(self):
        deadline = parse_deadline("Dec 27, 2026 23:59 UTC")
        now = datetime(2026, 12, 23, 15, 56, tzinfo=timezone.utc)
        result = report(deadline, now=now, buffer_hours=6)
        self.assertEqual(result["status"], "OPEN")
        self.assertEqual(result["deadline_bangkok"],
                         "2026-12-28T06:59:00+07:00")
        self.assertEqual(result["safe_submit_by_bangkok"],
                         "2026-12-28T00:59:00+07:00")
        self.assertGreater(result["remaining_seconds"], 0)

    def test_closed_after_deadline(self):
        deadline = parse_deadline("Dec 20, 2026 23:59 UTC")
        now = datetime(2026, 12, 23, tzinfo=timezone.utc)
        result = report(deadline, now=now)
        self.assertEqual(result["status"], "CLOSED")
        self.assertLess(result["remaining_seconds"], 0)


if __name__ == "__main__":
    unittest.main()
