#!/usr/bin/env python3
"""Tests for commit_message_check. Run: python3 -m unittest -v"""

import unittest

from commit_message_check import check_message


def codes(message, **kwargs):
    return [p.code for p in check_message(message, **kwargs).problems]


class TestValid(unittest.TestCase):
    def test_plain_feat(self):
        report = check_message("feat: add holder concentration tool")
        self.assertTrue(report.ok)
        self.assertEqual(report.type, "feat")
        self.assertIsNone(report.scope)
        self.assertFalse(report.breaking)

    def test_scope_and_body(self):
        msg = ("fix(rpc): classify HTTP 500 reverts as reverts\n"
               "\n"
               "The node wraps the revert in a 500; the status code\n"
               "alone must not turn it into a transport failure.")
        report = check_message(msg)
        self.assertTrue(report.ok, report.problems)
        self.assertEqual(report.scope, "rpc")

    def test_scope_with_slash_and_dash(self):
        self.assertTrue(check_message(
            "docs(tools/commit-message-check): document the house rules").ok)

    def test_breaking_with_footer(self):
        msg = ("feat(api)!: drop the v1 report fields\n"
               "\n"
               "BREAKING CHANGE: v1 fields are removed; use v2 names.")
        report = check_message(msg)
        self.assertTrue(report.ok, report.problems)
        self.assertTrue(report.breaking)

    def test_breaking_footer_alone(self):
        msg = ("fix: rename the verdict field\n"
               "\n"
               "BREAKING CHANGE: verdict is now called outcome.")
        self.assertTrue(check_message(msg).ok)

    def test_short_sha_in_body_is_fine(self):
        msg = ("chore: record the shipped commit\n"
               "\n"
               "Shipped as e7b0bd06590833267868069e8c6dbcc55f3a4b9a on main.")
        # A full 40-hex git SHA without 0x is not a wallet or a key.
        self.assertTrue(check_message(msg).ok)

    def test_long_url_line_exempt(self):
        msg = ("docs: link the weekly index\n"
               "\n"
               "See https://github.com/trungngo69/omni-x/blob/main/docs/weekly/2026-W52.md for the list.")
        self.assertTrue(check_message(msg).ok)

    def test_merge_allowed_with_flag(self):
        msg = "Merge branch 'feature/x' into main"
        self.assertTrue(check_message(msg, allow_merge=True).ok)


class TestShape(unittest.TestCase):
    def test_empty(self):
        self.assertEqual(codes("  \n"), ["EMPTY_MESSAGE"])

    def test_missing_type(self):
        self.assertIn("MISSING_TYPE", codes("add a new tool for holders"))

    def test_unknown_type(self):
        self.assertIn("UNKNOWN_TYPE", codes("feature: add a new tool"))

    def test_invalid_scope(self):
        self.assertIn("INVALID_SCOPE", codes("feat(My Scope): add a tool"))

    def test_missing_space_after_colon(self):
        self.assertIn("MISSING_SPACE_AFTER_COLON",
                      codes("feat:add a holder tool"))

    def test_subject_too_long(self):
        msg = "feat: " + "x" * 70
        self.assertIn("SUBJECT_TOO_LONG", codes(msg))

    def test_description_too_short(self):
        self.assertIn("DESCRIPTION_TOO_SHORT", codes("fix: typo"))

    def test_description_capitalized(self):
        self.assertIn("DESCRIPTION_CAPITALIZED",
                      codes("feat: Add a holder tool"))

    def test_trailing_period(self):
        self.assertIn("DESCRIPTION_TRAILING_PERIOD",
                      codes("feat: add a holder tool."))

    def test_placeholder(self):
        self.assertIn("PLACEHOLDER", codes("feat: add holder tool TODO"))

    def test_vague_description(self):
        self.assertIn("VAGUE_DESCRIPTION", codes("chore: update code"))

    def test_missing_blank_line(self):
        msg = "feat: add a holder tool\nBody starts immediately."
        self.assertIn("MISSING_BLANK_LINE", codes(msg))

    def test_body_line_too_long(self):
        msg = "feat: add a holder tool\n\n" + "word " * 25
        self.assertIn("BODY_LINE_TOO_LONG", codes(msg))

    def test_breaking_bang_without_footer(self):
        self.assertIn("BREAKING_FOOTER_MISSING",
                      codes("feat(api)!: drop the v1 report fields"))

    def test_merge_refused_by_default(self):
        self.assertIn("MERGE_SUBJECT",
                      codes("Merge branch 'feature/x' into main"))

    def test_all_problems_reported(self):
        # Capitalized, trailing period and placeholder in one pass.
        found = codes("feat: Add the TODO holder tool.")
        self.assertIn("DESCRIPTION_CAPITALIZED", found)
        self.assertIn("DESCRIPTION_TRAILING_PERIOD", found)
        self.assertIn("PLACEHOLDER", found)


class TestSecrets(unittest.TestCase):
    def test_private_key_hex(self):
        msg = "chore: rotate signer " + "ab" * 32
        self.assertIn("SECRET_DETECTED", codes(msg))

    def test_github_token(self):
        msg = "ci: use token ghp_" + "A" * 36 + " for the job"
        self.assertIn("SECRET_DETECTED", codes(msg))

    def test_openai_style_key(self):
        msg = "chore: set key sk-proj-" + "x" * 24
        self.assertIn("SECRET_DETECTED", codes(msg))

    def test_labelled_password(self):
        msg = "chore: note the login\n\npassword = hunter2example"
        self.assertIn("SECRET_DETECTED", codes(msg))

    def test_seed_phrase_label(self):
        msg = "docs: backup note\n\nseed phrase: word word word"
        self.assertIn("SECRET_DETECTED", codes(msg))

    def test_wallet_address(self):
        msg = "feat: pay out to 0x" + "1" * 40 + " today"
        self.assertIn("WALLET_ADDRESS", codes(msg))

    def test_secret_in_body_of_valid_subject(self):
        msg = ("feat: add payout script\n"
               "\n"
               "Uses api_key=abc123examplevalue for now.")
        found = codes(msg)
        self.assertIn("SECRET_DETECTED", found)
        self.assertNotIn("MISSING_TYPE", found)


if __name__ == "__main__":
    unittest.main()
