import unittest

from media_qc_checklist import (
    FAIL,
    NOT_READY,
    PASS,
    READY,
    UNKNOWN,
    check_filename,
    evaluate,
    slugify,
    versioned_filename,
)


def good_spec(**overrides):
    spec = {
        "filename": "aurora-launch-2026-12-22-v3.png",
        "existing_names": [
            "aurora-launch-2026-12-22-v1.png",
            "aurora-launch-2026-12-22-v2.png",
        ],
        "expected_text": ["Aurora is live", "Trade from one balance"],
        "rendered_text": "Aurora is live\nTrade from one balance",
        "logo_required": True,
        "logo_is_real_asset": True,
        "expected_aspect": "16:9",
        "actual_size": [1600, 900],
        "viewed_small": True,
    }
    spec.update(overrides)
    return spec


def item(items, name):
    return next(i for i in items if i.name == name)


class SlugTests(unittest.TestCase):
    def test_accents_fold_and_junk_collapses(self):
        self.assertEqual(slugify("Café  Launch!! 2026"), "cafe-launch-2026")

    def test_nothing_slugable_refuses(self):
        with self.assertRaises(ValueError):
            slugify("!!! ---")


class FilenameBuildTests(unittest.TestCase):
    def test_builds_versioned_name(self):
        self.assertEqual(
            versioned_filename("Aurora Launch", "2026-12-22", 3, "PNG"),
            "aurora-launch-2026-12-22-v3.png",
        )

    def test_impossible_date_refused(self):
        with self.assertRaises(ValueError):
            versioned_filename("aurora", "2026-02-30", 1, "png")

    def test_version_must_be_positive_int(self):
        for bad in (0, -1, 1.5, True, "2"):
            with self.assertRaises(ValueError):
                versioned_filename("aurora", "2026-12-22", bad, "png")

    def test_working_file_extension_refused(self):
        with self.assertRaises(ValueError):
            versioned_filename("aurora", "2026-12-22", 1, "psd")


class FilenameCheckTests(unittest.TestCase):
    def test_fresh_versioned_name_passes(self):
        verdict = check_filename(
            "aurora-launch-2026-12-22-v3.png",
            ["aurora-launch-2026-12-22-v2.png"],
        )
        self.assertEqual(verdict.status, PASS)
        self.assertEqual(verdict.parsed["version"], 3)

    def test_reused_name_fails_even_when_well_formed(self):
        # The cache trap: new bytes under the name already sent.
        verdict = check_filename(
            "aurora-launch-2026-12-22-v2.png",
            ["aurora-launch-2026-12-22-v2.png"],
        )
        self.assertEqual(verdict.status, FAIL)
        self.assertTrue(any("already used" in p for p in verdict.problems))

    def test_unversioned_name_fails(self):
        self.assertEqual(check_filename("aurora-launch.png").status, FAIL)

    def test_version_zero_and_uppercase_fail(self):
        self.assertEqual(
            check_filename("aurora-2026-12-22-v0.png").status, FAIL
        )
        self.assertEqual(
            check_filename("Aurora-2026-12-22-v1.png").status, FAIL
        )

    def test_impossible_date_in_name_fails(self):
        verdict = check_filename("aurora-2026-02-30-v1.png")
        self.assertEqual(verdict.status, FAIL)
        self.assertTrue(any("calendar" in p for p in verdict.problems))

    def test_path_instead_of_filename_fails(self):
        self.assertEqual(
            check_filename("out/aurora-2026-12-22-v1.png").status, FAIL
        )


class EvaluateTests(unittest.TestCase):
    def test_complete_evidence_is_ready(self):
        verdict, items = evaluate(good_spec())
        self.assertEqual(verdict, READY)
        self.assertTrue(all(i.status == PASS for i in items))

    def test_missing_evidence_is_unknown_and_blocks(self):
        spec = good_spec()
        del spec["viewed_small"]
        verdict, items = evaluate(spec)
        self.assertEqual(item(items, "viewed-small").status, UNKNOWN)
        self.assertEqual(verdict, NOT_READY)

    def test_empty_spec_never_ready(self):
        verdict, items = evaluate({})
        self.assertEqual(verdict, NOT_READY)
        self.assertTrue(all(i.status == UNKNOWN for i in items))

    def test_rendered_text_must_match_exactly(self):
        # One wrong word in the render is a failure, not "close".
        verdict, items = evaluate(
            good_spec(rendered_text="Aurora is live\nTrade from one balanse")
        )
        self.assertEqual(item(items, "rendered-text").status, FAIL)
        self.assertEqual(verdict, NOT_READY)

    def test_placeholder_and_em_dash_fail(self):
        _, items = evaluate(
            good_spec(
                expected_text=["Aurora is live"],
                rendered_text="Aurora is live — lorem ipsum",
            )
        )
        self.assertEqual(item(items, "no-placeholder").status, FAIL)
        self.assertEqual(item(items, "no-em-dash").status, FAIL)

    def test_redrawn_logo_fails_unrecorded_logo_unknown(self):
        _, items = evaluate(good_spec(logo_is_real_asset=False))
        self.assertEqual(item(items, "logo").status, FAIL)
        spec = good_spec()
        del spec["logo_is_real_asset"]
        _, items = evaluate(spec)
        self.assertEqual(item(items, "logo").status, UNKNOWN)

    def test_logo_not_required_passes_without_asset(self):
        spec = good_spec(logo_required=False)
        del spec["logo_is_real_asset"]
        verdict, items = evaluate(spec)
        self.assertEqual(item(items, "logo").status, PASS)
        self.assertEqual(verdict, READY)

    def test_aspect_ratio_exact_cross_multiplication(self):
        _, items = evaluate(good_spec(actual_size=[1599, 900]))
        self.assertEqual(item(items, "aspect-ratio").status, FAIL)
        _, items = evaluate(good_spec(actual_size=[1920, 1080]))
        self.assertEqual(item(items, "aspect-ratio").status, PASS)

    def test_reused_filename_blocks_ready(self):
        verdict, items = evaluate(
            good_spec(filename="aurora-launch-2026-12-22-v2.png")
        )
        self.assertEqual(item(items, "filename").status, FAIL)
        self.assertEqual(verdict, NOT_READY)


if __name__ == "__main__":
    unittest.main()
