#!/usr/bin/env python3
"""Tests for bounty_evidence_pack. Run: python3 -m unittest -v"""

import unittest
from datetime import date

from bounty_evidence_pack import check_pack

TODAY = date(2026, 12, 25)
TX = "0x" + "ab" * 32


def claim(**overrides):
    base = {
        "id": "post-1",
        "claim": "Published the launch post",
        "date": "2026-12-24",
        "requires": ["link", "screenshot"],
        "evidence": [
            {"type": "link", "url": "https://x.com/example/status/123",
             "captured": "2026-12-24"},
            {"type": "screenshot", "path": "evidence/post-1.png",
             "source": "real_capture", "captured": "2026-12-24"},
        ],
    }
    base.update(overrides)
    return base


def codes(pack):
    return check_pack(pack, today=TODAY).codes()


class TestReady(unittest.TestCase):
    def test_complete_pack_is_ready(self):
        report = check_pack({"claims": [claim()]}, today=TODAY)
        self.assertEqual(report.verdict, "READY")
        self.assertEqual(report.problems, [])

    def test_transaction_evidence(self):
        c = claim(requires=["transaction"],
                  evidence=[{"type": "transaction", "tx_hash": TX,
                             "chain": "bsc", "captured": "2026-12-24"}])
        self.assertEqual(codes({"claims": [c]}), [])

    def test_screenshot_with_valid_sha256(self):
        c = claim()
        c["evidence"][1]["sha256"] = "cd" * 32
        self.assertEqual(codes({"claims": [c]}), [])

    def test_two_claims_distinct_evidence(self):
        other = claim(id="post-2")
        other["evidence"] = [
            {"type": "link", "url": "https://x.com/example/status/456"},
            {"type": "screenshot", "path": "evidence/post-2.png",
             "source": "real_capture"},
        ]
        self.assertEqual(codes({"claims": [claim(), other]}), [])


class TestRefusals(unittest.TestCase):
    def test_empty_pack(self):
        self.assertIn("EMPTY_PACK", codes({"claims": []}))

    def test_no_evidence(self):
        self.assertIn("NO_EVIDENCE", codes({"claims": [claim(evidence=[])]}))

    def test_missing_required_type(self):
        c = claim(evidence=[{"type": "link",
                             "url": "https://x.com/example/status/123"}])
        self.assertIn("MISSING_REQUIRED_EVIDENCE", codes({"claims": [c]}))

    def test_placeholder_link(self):
        c = claim()
        c["evidence"][0]["url"] = "https://example.com/your-post"
        self.assertIn("PLACEHOLDER", codes({"claims": [c]}))

    def test_todo_link(self):
        c = claim()
        c["evidence"][0]["url"] = "TODO"
        self.assertIn("PLACEHOLDER", codes({"claims": [c]}))

    def test_http_link_refused(self):
        c = claim()
        c["evidence"][0]["url"] = "http://x.com/example/status/123"
        self.assertIn("LINK_NOT_HTTPS", codes({"claims": [c]}))

    def test_localhost_link_refused(self):
        c = claim()
        c["evidence"][0]["url"] = "https://localhost:8080/post"
        self.assertIn("LINK_NOT_PUBLIC", codes({"claims": [c]}))

    def test_rendered_card_is_not_a_screenshot(self):
        c = claim()
        c["evidence"][1]["source"] = "rendered_card"
        self.assertIn("SCREENSHOT_NOT_REAL_CAPTURE", codes({"claims": [c]}))

    def test_screenshot_source_missing(self):
        c = claim()
        del c["evidence"][1]["source"]
        self.assertIn("SCREENSHOT_NOT_REAL_CAPTURE", codes({"claims": [c]}))

    def test_screenshot_not_image(self):
        c = claim()
        c["evidence"][1]["path"] = "evidence/post-1.txt"
        self.assertIn("SCREENSHOT_NOT_IMAGE", codes({"claims": [c]}))

    def test_screenshot_bad_sha256(self):
        c = claim()
        c["evidence"][1]["sha256"] = "not-a-hash"
        self.assertIn("SCREENSHOT_BAD_SHA256", codes({"claims": [c]}))

    def test_same_screenshot_two_claims(self):
        other = claim(id="post-2")
        other["evidence"] = [
            {"type": "link", "url": "https://x.com/example/status/456"},
            {"type": "screenshot", "path": "evidence/post-1.png",
             "source": "real_capture"},
        ]
        self.assertIn("EVIDENCE_REUSED", codes({"claims": [claim(), other]}))

    def test_tx_hash_truncated(self):
        c = claim(requires=["transaction"],
                  evidence=[{"type": "transaction", "tx_hash": "0xabcd",
                             "chain": "bsc"}])
        self.assertIn("TX_HASH_INVALID", codes({"claims": [c]}))

    def test_tx_chain_missing(self):
        c = claim(requires=["transaction"],
                  evidence=[{"type": "transaction", "tx_hash": TX}])
        self.assertIn("TX_CHAIN_MISSING", codes({"claims": [c]}))

    def test_captured_in_future(self):
        c = claim()
        c["evidence"][0]["captured"] = "2026-12-26"
        self.assertIn("CAPTURED_IN_FUTURE", codes({"claims": [c]}))

    def test_captured_before_claim(self):
        c = claim()
        c["evidence"][1]["captured"] = "2026-12-20"
        self.assertIn("CAPTURED_BEFORE_CLAIM", codes({"claims": [c]}))

    def test_duplicate_claim_id(self):
        other = claim()
        other["evidence"] = [
            {"type": "link", "url": "https://x.com/example/status/789"},
            {"type": "screenshot", "path": "evidence/other.png",
             "source": "real_capture"},
        ]
        self.assertIn("DUPLICATE_CLAIM_ID", codes({"claims": [claim(), other]}))

    def test_unknown_evidence_type(self):
        c = claim(evidence=[{"type": "video", "url": "https://x.com/v/1"}])
        self.assertIn("UNKNOWN_EVIDENCE_TYPE", codes({"claims": [c]}))

    def test_not_ready_verdict(self):
        report = check_pack({"claims": [claim(evidence=[])]}, today=TODAY)
        self.assertEqual(report.verdict, "NOT_READY")


if __name__ == "__main__":
    unittest.main()
