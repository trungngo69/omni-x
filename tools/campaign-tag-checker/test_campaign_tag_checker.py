import unittest

from campaign_tag_checker import check


class CheckTest(unittest.TestCase):
    def test_all_present(self):
        draft = "shipping with @ExampleLabs today #BuildInPublic https://example.com/quest"
        result = check(draft, ["@ExampleLabs"], ["#BuildInPublic"],
                       ["https://example.com/quest"])
        self.assertTrue(result["ok"])
        self.assertEqual(result["missing"], [])

    def test_missing_handle_reported(self):
        result = check("no tags here", handles=["@ExampleLabs"])
        self.assertFalse(result["ok"])
        self.assertEqual(result["missing"], ["@ExampleLabs"])

    def test_case_insensitive(self):
        result = check("thanks @examplelabs #buildinpublic",
                       handles=["@ExampleLabs"], hashtags=["#BuildInPublic"])
        self.assertTrue(result["ok"])

    def test_longer_handle_does_not_satisfy_shorter(self):
        # @ExampleLabsX is a different account; it must not pass for @ExampleLabs.
        result = check("thanks @ExampleLabsX", handles=["@ExampleLabs"])
        self.assertFalse(result["ok"])

    def test_longer_hashtag_does_not_satisfy_shorter(self):
        result = check("#BuildInPublic2026", hashtags=["#BuildInPublic"])
        self.assertFalse(result["ok"])

    def test_handle_without_at_sign_in_brief(self):
        result = check("hi @ExampleLabs", handles=["ExampleLabs"])
        self.assertTrue(result["ok"])

    def test_link_trailing_slash_ignored(self):
        result = check("see https://example.com/quest/",
                       links=["https://example.com/quest"])
        self.assertTrue(result["ok"])

    def test_different_link_is_missing(self):
        result = check("see https://example.com/other",
                       links=["https://example.com/quest"])
        self.assertFalse(result["ok"])

    def test_mixed_present_and_missing(self):
        result = check("hi @ExampleLabs", handles=["@ExampleLabs"],
                       hashtags=["#Quest"], links=["https://example.com"])
        self.assertEqual(result["present"], ["@ExampleLabs"])
        self.assertEqual(result["missing"], ["#Quest", "https://example.com"])


if __name__ == "__main__":
    unittest.main()
