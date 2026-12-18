import copy
import unittest

from x_article_coverage import validate

VALID = {
    "account": "@example",
    "topic": "agent wallets",
    "checked_at": "2026-12-17",
    "surfaces": {
        "search": {"checked": True, "query": "from:example agent wallets", "found": []},
        "articles_tab": {"checked": True, "found": []},
        "profile_timeline": {"checked": True, "scrolled_to": "2026-12-01", "found": []},
    },
    "conclusion": "unused",
}


class ValidateTest(unittest.TestCase):
    def log(self):
        return copy.deepcopy(VALID)

    def test_full_coverage_unused_passes(self):
        self.assertEqual(validate(self.log()), [])

    def test_search_alone_cannot_conclude_unused(self):
        log = self.log()
        log["surfaces"]["articles_tab"]["checked"] = False
        log["surfaces"]["profile_timeline"]["checked"] = False
        errors = validate(log)
        self.assertEqual(len(errors), 2)
        self.assertIn("articles_tab", errors[0])

    def test_missing_articles_tab_blocks_unused(self):
        log = self.log()
        del log["surfaces"]["articles_tab"]
        self.assertTrue(any("articles_tab" in e for e in validate(log)))

    def test_found_article_blocks_unused(self):
        log = self.log()
        log["surfaces"]["articles_tab"]["found"] = ["https://x.com/example/status/1"]
        self.assertTrue(any("found on articles_tab" in e for e in validate(log)))

    def test_used_with_evidence_passes(self):
        log = self.log()
        log["conclusion"] = "used"
        log["surfaces"]["profile_timeline"]["found"] = ["https://x.com/example/status/2"]
        self.assertEqual(validate(log), [])

    def test_used_without_evidence_fails(self):
        log = self.log()
        log["conclusion"] = "used"
        self.assertTrue(any("evidence" in e for e in validate(log)))

    def test_inconclusive_needs_no_surfaces(self):
        log = self.log()
        log["conclusion"] = "inconclusive"
        log["surfaces"]["articles_tab"]["checked"] = False
        self.assertEqual(validate(log), [])

    def test_bad_date_and_handle_fail(self):
        log = self.log()
        log["checked_at"] = "17/12/2026"
        log["account"] = "example"
        errors = validate(log)
        self.assertEqual(len(errors), 2)

    def test_unknown_conclusion_fails(self):
        log = self.log()
        log["conclusion"] = "probably-free"
        self.assertTrue(any("conclusion" in e for e in validate(log)))


if __name__ == "__main__":
    unittest.main()
