#!/usr/bin/env python3
"""Tests for weekly_index. Run: python3 -m unittest -v"""

import unittest
from datetime import date

from weekly_index import (
    Refusal,
    check_markdown_links,
    parse_entries,
    render_index,
    week_bounds,
    week_label,
)

WEEK_OF = date(2026, 12, 23)  # Wednesday of 2026-W52
TODAY = date(2026, 12, 29)
KNOWN = {"tools/rpc-error-classifier", "tools/holder-concentration", "docs/bounties.md"}


def entry(**overrides):
    base = {
        "date": "2026-12-21",
        "title": "rpc-error-classifier",
        "path": "tools/rpc-error-classifier",
        "summary": "Transport failure is not an on-chain revert.",
    }
    base.update(overrides)
    return base


def parse(raw, **kwargs):
    kwargs.setdefault("week_of", WEEK_OF)
    kwargs.setdefault("today", TODAY)
    kwargs.setdefault("known_paths", KNOWN)
    return parse_entries(raw, **kwargs)


class WeekMath(unittest.TestCase):
    def test_bounds_monday_to_sunday(self):
        self.assertEqual(week_bounds(date(2026, 12, 23)), (date(2026, 12, 21), date(2026, 12, 27)))

    def test_sunday_belongs_to_same_week(self):
        self.assertEqual(week_bounds(date(2026, 12, 27))[0], date(2026, 12, 21))

    def test_label(self):
        self.assertEqual(week_label(date(2026, 12, 23)), "2026-W52")
        self.assertEqual(week_label(date(2026, 12, 28)), "2026-W53")


class ParseEntries(unittest.TestCase):
    def assert_refusal(self, code, raw, **kwargs):
        with self.assertRaises(Refusal) as ctx:
            parse(raw, **kwargs)
        self.assertEqual(ctx.exception.code, code)

    def test_happy_path_sorted(self):
        entries = parse([
            entry(date="2026-12-27", title="holder-concentration",
                  path="tools/holder-concentration"),
            entry(),
        ])
        self.assertEqual([e.title for e in entries],
                         ["rpc-error-classifier", "holder-concentration"])

    def test_empty_refused(self):
        self.assert_refusal("EMPTY", [])

    def test_out_of_week_refused_both_sides(self):
        self.assert_refusal("OUT_OF_WEEK", [entry(date="2026-12-20")])
        self.assert_refusal("OUT_OF_WEEK", [entry(date="2026-12-28")])

    def test_future_refused(self):
        self.assert_refusal("FUTURE_DATE", [entry(date="2026-12-25")],
                            today=date(2026, 12, 24))

    def test_invalid_dates_refused(self):
        self.assert_refusal("INVALID_DATE", [entry(date="21/12/2026")])
        self.assert_refusal("INVALID_DATE", [entry(date="2026-02-30")])

    def test_dead_path_refused(self):
        self.assert_refusal("DEAD_LINK", [entry(path="tools/no-such-tool")])

    def test_known_file_ancestor_path_accepted(self):
        entries = parse([entry(path="docs")])
        self.assertEqual(entries[0].path, "docs")

    def test_path_traversal_refused(self):
        self.assert_refusal("INVALID_PATH", [entry(path="../secret")])
        self.assert_refusal("INVALID_PATH", [entry(path="/etc/passwd")])
        self.assert_refusal("INVALID_PATH", [entry(path="tools\\x")])

    def test_both_and_neither_target_refused(self):
        both = entry(url="https://github.com/trungngo69/omni-x")
        self.assert_refusal("TARGET_AMBIGUOUS", [both])
        neither = entry()
        del neither["path"]
        self.assert_refusal("TARGET_AMBIGUOUS", [neither])

    def test_http_and_credential_and_placeholder_urls_refused(self):
        def url_entry(url):
            item = entry(url=url)
            del item["path"]
            return [item]
        self.assert_refusal("INVALID_URL", url_entry("http://github.com/x"))
        self.assert_refusal("CREDENTIAL_IN_URL", url_entry("https://user:pass@github.com/x"))
        self.assert_refusal("PLACEHOLDER", url_entry("https://example.com/x"))

    def test_url_status_checks(self):
        item = entry(url="https://github.com/trungngo69/omni-x")
        del item["path"]
        self.assert_refusal("DEAD_LINK", [item], url_status=lambda u: 404)
        self.assert_refusal("LINK_UNVERIFIED", [item], url_status=lambda u: None)
        self.assertEqual(len(parse([item], url_status=lambda u: 200)), 1)

    def test_duplicate_title_and_target_refused(self):
        self.assert_refusal("DUPLICATE", [entry(), entry(date="2026-12-22")])
        self.assert_refusal("DUPLICATE", [
            entry(),
            entry(date="2026-12-22", title="other", path="tools/rpc-error-classifier"),
        ])

    def test_placeholder_and_injection_refused(self):
        self.assert_refusal("PLACEHOLDER", [entry(summary="TODO write this")])
        self.assert_refusal("LINK_INJECTION", [entry(title="[x](https://evil.example)")])

    def test_unknown_field_refused(self):
        self.assert_refusal("UNKNOWN_FIELD", [entry(owner="someone")])


class RenderAndCheck(unittest.TestCase):
    def test_render_relative_links_and_pipe_escape(self):
        entries = parse([entry(summary="a | b")])
        text = render_index(entries, week_of=WEEK_OF)
        self.assertIn("# 2026-W52: 2026-12-21 to 2026-12-27", text)
        self.assertIn("[rpc-error-classifier](../../tools/rpc-error-classifier)", text)
        self.assertIn("a \\| b", text)

    def test_rendered_index_passes_own_link_check(self):
        entries = parse([
            entry(),
            entry(date="2026-12-27", title="holder-concentration",
                  path="tools/holder-concentration"),
        ])
        text = render_index(entries, week_of=WEEK_OF)
        targets = check_markdown_links(text, known_paths=KNOWN)
        self.assertEqual(len(targets), 2)

    def test_dead_link_in_existing_index_refused(self):
        text = "[gone](../../tools/gone)\n"
        with self.assertRaises(Refusal) as ctx:
            check_markdown_links(text, known_paths=KNOWN)
        self.assertEqual(ctx.exception.code, "DEAD_LINK")

    def test_link_escaping_repo_refused(self):
        with self.assertRaises(Refusal) as ctx:
            check_markdown_links("[x](../../../etc/passwd)\n", known_paths=KNOWN)
        self.assertEqual(ctx.exception.code, "INVALID_PATH")

    def test_no_links_refused(self):
        with self.assertRaises(Refusal) as ctx:
            check_markdown_links("no links here\n", known_paths=KNOWN)
        self.assertEqual(ctx.exception.code, "EMPTY")

    def test_anchor_and_mailto_skipped(self):
        text = "[top](#top) [mail](mailto:a@b.c) [doc](../bounties.md)\n"
        targets = check_markdown_links(text, known_paths=KNOWN)
        self.assertEqual(len(targets), 3)


if __name__ == "__main__":
    unittest.main()
