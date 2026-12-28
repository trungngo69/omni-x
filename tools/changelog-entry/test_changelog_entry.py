#!/usr/bin/env python3
"""Tests for changelog_entry. Run: python3 -m unittest -v"""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from changelog_entry import ChangelogError, insert_entry, make_entry

TODAY = "2026-12-28"
SOURCE = "https://github.com/trungngo69/omni-x/commit/511140a"


def entry(**overrides):
    args = dict(
        day="2026-12-28",
        category="Added",
        summary="Holder concentration metrics",
        source_url=SOURCE,
        today=TODAY,
    )
    args.update(overrides)
    return make_entry(**args)


class EntryValidationTest(unittest.TestCase):
    def assert_code(self, code, **overrides):
        with self.assertRaises(ChangelogError) as caught:
            entry(**overrides)
        self.assertEqual(caught.exception.code, code)

    def test_block_shape(self):
        self.assertEqual(
            entry().block,
            "## 2026-12-28\n\n### Added\n\n"
            f"- Holder concentration metrics. ([source]({SOURCE}))\n",
        )

    def test_category_case_insensitive(self):
        self.assertEqual(entry(category=" fixed ").category, "Fixed")

    def test_unknown_category_refused(self):
        self.assert_code("INVALID_CATEGORY", category="Improved")

    def test_regional_date_format_refused(self):
        self.assert_code("INVALID_DATE", day="28/12/2026")

    def test_impossible_date_refused(self):
        self.assert_code("INVALID_DATE", day="2026-02-30")

    def test_future_date_refused(self):
        self.assert_code("FUTURE_DATE", day="2026-12-29")

    def test_today_is_allowed(self):
        self.assertEqual(entry(day=TODAY).day.isoformat(), TODAY)

    def test_summary_whitespace_collapsed_and_period_added(self):
        made = entry(summary="  Fixed   the\n  scale trap ")
        self.assertEqual(made.summary, "Fixed the scale trap.")

    def test_summary_keeps_existing_punctuation(self):
        self.assertEqual(entry(summary="It works!").summary, "It works!")

    def test_empty_summary_refused(self):
        self.assert_code("EMPTY_SUMMARY", summary="   ")

    def test_summary_link_injection_refused(self):
        self.assert_code("INVALID_SUMMARY", summary="See [docs](https://x.example/a)")

    def test_summary_too_long_refused(self):
        self.assert_code("SUMMARY_TOO_LONG", summary="x" * 241)

    def test_http_source_refused(self):
        self.assert_code("INVALID_SOURCE_URL",
                         source_url="http://github.com/trungngo69/omni-x")

    def test_source_with_credentials_refused(self):
        self.assert_code(
            "INVALID_SOURCE_URL",
            source_url="https://user:secret@github.com/trungngo69/omni-x",
        )

    def test_placeholder_source_refused(self):
        self.assert_code("PLACEHOLDER_SOURCE",
                         source_url="https://example.com/releases/1")

    def test_homepage_source_refused(self):
        self.assert_code("SOURCE_TOO_GENERAL", source_url="https://github.com/")

    def test_source_with_parentheses_refused(self):
        self.assert_code("INVALID_SOURCE_URL",
                         source_url="https://en.wikipedia.org/wiki/Change_(log)")

    def test_source_without_public_host_refused(self):
        self.assert_code("INVALID_SOURCE_URL", source_url="https://intranet/releases/1")


class InsertTest(unittest.TestCase):
    def test_insert_into_title_only(self):
        result = insert_entry("# Changelog\n", entry())
        self.assertTrue(result.startswith("# Changelog\n\n## 2026-12-28\n"))
        self.assertTrue(result.endswith("\n"))

    def test_newer_date_goes_first(self):
        text = insert_entry("# Changelog\n", entry(
            day="2026-12-27", summary="Older thing",
            source_url="https://github.com/trungngo69/omni-x/commit/aaaaaaa"))
        result = insert_entry(text, entry())
        self.assertLess(result.index("## 2026-12-28"), result.index("## 2026-12-27"))

    def test_older_date_goes_last(self):
        text = insert_entry("# Changelog\n", entry())
        result = insert_entry(text, entry(
            day="2026-12-20", summary="Older thing",
            source_url="https://github.com/trungngo69/omni-x/commit/bbbbbbb"))
        self.assertLess(result.index("## 2026-12-28"), result.index("## 2026-12-20"))

    def test_middle_date_inserted_in_order(self):
        text = "# Changelog\n"
        for day, tag in (("2026-12-28", "c"), ("2026-12-20", "a")):
            text = insert_entry(text, entry(
                day=day, summary=f"Thing {tag}",
                source_url=f"https://github.com/trungngo69/omni-x/commit/{tag * 7}"))
        text = insert_entry(text, entry(
            day="2026-12-24", summary="Thing b",
            source_url="https://github.com/trungngo69/omni-x/commit/bbbbbbb"))
        positions = [text.index(f"## 2026-12-{d}") for d in ("28", "24", "20")]
        self.assertEqual(positions, sorted(positions))

    def test_same_date_same_category_appends_bullet(self):
        text = insert_entry("# Changelog\n", entry())
        result = insert_entry(text, entry(
            summary="Second tool",
            source_url="https://github.com/trungngo69/omni-x/commit/ccccccc"))
        self.assertEqual(result.count("## 2026-12-28"), 1)
        self.assertEqual(result.count("### Added"), 1)
        self.assertLess(result.index("Holder concentration"),
                        result.index("Second tool"))

    def test_same_date_new_category_in_canonical_order(self):
        text = insert_entry("# Changelog\n", entry(category="Fixed"))
        result = insert_entry(text, entry(
            category="Added", summary="New tool",
            source_url="https://github.com/trungngo69/omni-x/commit/ddddddd"))
        self.assertLess(result.index("### Added"), result.index("### Fixed"))

    def test_duplicate_entry_refused(self):
        text = insert_entry("# Changelog\n", entry())
        with self.assertRaises(ChangelogError) as caught:
            insert_entry(text, entry())
        self.assertEqual(caught.exception.code, "DUPLICATE_ENTRY")

    def test_duplicate_ignores_case_and_trailing_period(self):
        text = insert_entry("# Changelog\n", entry())
        with self.assertRaises(ChangelogError) as caught:
            insert_entry(text, entry(summary="holder concentration METRICS."))
        self.assertEqual(caught.exception.code, "DUPLICATE_ENTRY")

    def test_same_summary_different_source_allowed(self):
        text = insert_entry("# Changelog\n", entry())
        result = insert_entry(text, entry(
            day="2026-12-27",
            source_url="https://github.com/trungngo69/omni-x/commit/eeeeeee"))
        self.assertIn("## 2026-12-27", result)

    def test_unreleased_and_trailing_section_preserved(self):
        text = (
            "# Changelog\n\n## [Unreleased]\n\n### Added\n\n- Work in progress.\n\n"
            "## 2026-12-20\n\n### Fixed\n\n- Old fix. ([source](https://github.com/a/b))\n\n"
            "## Links\n\n- Project home.\n"
        )
        result = insert_entry(text, entry())
        self.assertLess(result.index("## [Unreleased]"), result.index("## 2026-12-28"))
        self.assertLess(result.index("## 2026-12-28"), result.index("## 2026-12-20"))
        self.assertLess(result.index("## 2026-12-20"), result.index("## Links"))
        self.assertIn("- Work in progress.", result)

    def test_duplicate_date_section_is_malformed(self):
        text = "## 2026-12-20\n\n### Added\n\n- One.\n\n## 2026-12-20\n\n### Fixed\n\n- Two.\n"
        with self.assertRaises(ChangelogError) as caught:
            insert_entry(text, entry())
        self.assertEqual(caught.exception.code, "MALFORMED_CHANGELOG")

    def test_crlf_normalized(self):
        result = insert_entry("# Changelog\r\n\r\n## 2026-12-20\r\n\r\n### Fixed\r\n\r\n- Old.\r\n",
                              entry())
        self.assertNotIn("\r", result)


class CliTest(unittest.TestCase):
    script = str(Path(__file__).with_name("changelog_entry.py"))

    def run_cli(self, *args):
        return subprocess.run(
            [sys.executable, self.script, *args],
            capture_output=True, text=True, check=False,
        )

    def base_args(self):
        return ["--date", "2026-12-28", "--today", TODAY, "--category", "Added",
                "--summary", "Holder concentration metrics", "--source", SOURCE]

    def test_cli_prints_block(self):
        done = self.run_cli(*self.base_args())
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("## 2026-12-28", done.stdout)

    def test_cli_error_code_and_exit(self):
        done = self.run_cli("--date", "2027-01-01", "--today", TODAY,
                            "--category", "Added", "--summary", "Future",
                            "--source", SOURCE)
        self.assertEqual(done.returncode, 2)
        self.assertIn("ERROR FUTURE_DATE", done.stderr)

    def test_cli_insert_and_dry_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "CHANGELOG.md"
            done = self.run_cli(*self.base_args(), "--file", str(path), "--create")
            self.assertEqual(done.returncode, 0, done.stderr)
            self.assertIn("## 2026-12-28", path.read_text(encoding="utf-8"))
            before = path.read_text(encoding="utf-8")
            done = self.run_cli(
                "--date", "2026-12-27", "--today", TODAY, "--category", "Fixed",
                "--summary", "Scale trap", "--source",
                "https://github.com/trungngo69/omni-x/commit/fffffff",
                "--file", str(path), "--dry-run")
            self.assertEqual(done.returncode, 0, done.stderr)
            self.assertIn("## 2026-12-27", done.stdout)
            self.assertEqual(path.read_text(encoding="utf-8"), before)

    def test_cli_missing_file_refused_without_create(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "CHANGELOG.md"
            done = self.run_cli(*self.base_args(), "--file", str(path))
            self.assertEqual(done.returncode, 2)
            self.assertIn("ERROR FILE_NOT_FOUND", done.stderr)
            self.assertFalse(path.exists())


if __name__ == "__main__":
    unittest.main()
