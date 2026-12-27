import io
import json
import unittest
from contextlib import redirect_stdout
from decimal import Decimal
from fractions import Fraction

from holder_concentration import ConcentrationError, analyze, main


class TestMetrics(unittest.TestCase):
    def test_doj_worked_example(self):
        # Public DOJ example: shares 30/30/20/20 percent give HHI 2600.
        result = analyze([30, 30, 20, 20], total_supply=100)
        self.assertEqual(result.hhi_points, Fraction(2600))
        self.assertEqual(result.top_shares[1], Fraction(3, 10))
        self.assertEqual(result.nakamoto, 2)
        self.assertEqual(result.effective_holders, Fraction(50, 13))
        self.assertEqual(result.gini, Fraction(1, 10))
        self.assertEqual(result.coverage, Fraction(1))
        self.assertFalse(result.hhi_is_lower_bound)

    def test_equal_holders(self):
        result = analyze([25, 25, 25, 25], total_supply=100)
        self.assertEqual(result.hhi_points, Fraction(2500))
        self.assertEqual(result.gini, Fraction(0))
        # 25 + 25 is exactly half, not above it, so a third holder is needed.
        self.assertEqual(result.nakamoto, 3)

    def test_single_holder(self):
        result = analyze([100], total_supply=100)
        self.assertEqual(result.hhi_points, Fraction(10_000))
        self.assertEqual(result.effective_holders, Fraction(1))
        self.assertEqual(result.nakamoto, 1)
        self.assertIn("SINGLE_HOLDER_MAJORITY", result.warnings)

    def test_partial_list_uses_supply_basis(self):
        result = analyze([30, 20], total_supply=1000)
        self.assertEqual(result.basis, "total_supply")
        self.assertEqual(result.coverage, Fraction(1, 20))
        self.assertEqual(result.top_shares[1], Fraction(3, 100))
        self.assertTrue(result.hhi_is_lower_bound)
        self.assertIsNone(result.nakamoto)
        self.assertIn("PARTIAL_LIST", result.warnings)
        self.assertIn("THRESHOLD_NOT_REACHED_IN_LIST", result.warnings)

    def test_no_supply_basis_is_listed_total_and_says_so(self):
        result = analyze([30, 20])
        self.assertEqual(result.basis, "listed_total")
        self.assertEqual(result.top_shares[1], Fraction(3, 5))
        self.assertIsNone(result.coverage)
        self.assertIn("NO_TOTAL_SUPPLY_BASIS_IS_LISTED_TOTAL", result.warnings)

    def test_top_n_shares(self):
        result = analyze([50, 25, 15, 10], total_supply=100, top_ns=(1, 2, 4))
        self.assertEqual(result.top_shares[2], Fraction(3, 4))
        self.assertEqual(result.top_shares[4], Fraction(1))

    def test_top_n_capped_warning(self):
        result = analyze([60, 40], top_ns=(10,))
        self.assertEqual(result.top_shares[10], Fraction(1))
        self.assertIn("TOP_N_CAPPED_AT_HOLDER_COUNT:10", result.warnings)

    def test_custom_threshold(self):
        result = analyze([20, 20, 20, 20, 20], total_supply=100, threshold="0.33")
        self.assertEqual(result.nakamoto, 2)

    def test_exact_string_and_decimal_inputs(self):
        result = analyze(["0.1", Decimal("0.2")])
        self.assertEqual(result.largest_share, Fraction(2, 3))
        self.assertEqual(result.listed_total, Fraction(3, 10))

    def test_duplicate_labels_merged(self):
        result = analyze([("a", 10), ("a", 10), ("b", 30)])
        self.assertEqual(result.holder_count, 2)
        self.assertEqual(result.largest_share, Fraction(3, 5))
        self.assertIn("DUPLICATE_LABEL_MERGED:a", result.warnings)

    def test_excluded_labels_reported_separately(self):
        result = analyze(
            [("burn", 500), ("a", 30), ("b", 20)],
            total_supply=1000,
            exclude_labels=["burn"],
        )
        self.assertEqual(result.excluded_total, Fraction(500))
        self.assertEqual(result.holder_count, 2)
        self.assertEqual(result.top_shares[1], Fraction(3, 100))
        self.assertEqual(result.coverage, Fraction(11, 20))

    def test_zero_balances_counted_not_ranked(self):
        result = analyze([50, 50, 0, 0], total_supply=100)
        self.assertEqual(result.holder_count, 2)
        self.assertEqual(result.zero_balance_count, 2)
        self.assertIn("ZERO_BALANCE_HOLDERS:2", result.warnings)

    def test_gini_extreme(self):
        # One holder has everything except dust: Gini approaches (n-1)/n.
        result = analyze([97, 1, 1, 1], total_supply=100)
        self.assertEqual(result.gini, Fraction(18, 25))


class TestRefusals(unittest.TestCase):
    def assert_code(self, code, fn):
        with self.assertRaises(ConcentrationError) as caught:
            fn()
        self.assertEqual(caught.exception.code, code)

    def test_float_refused(self):
        self.assert_code("FLOAT_INPUT", lambda: analyze([0.5, 0.5]))

    def test_negative_refused(self):
        self.assert_code("NEGATIVE_BALANCE", lambda: analyze([10, -1]))

    def test_empty_refused(self):
        self.assert_code("EMPTY_LIST", lambda: analyze([]))

    def test_all_zero_refused(self):
        self.assert_code("NO_POSITIVE_BALANCE", lambda: analyze([0, 0]))

    def test_exceeds_supply_refused(self):
        self.assert_code(
            "EXCEEDS_SUPPLY", lambda: analyze([60, 60], total_supply=100)
        )

    def test_grouped_number_refused(self):
        self.assert_code("GROUPED_NUMBER", lambda: analyze(["1,000", "5"]))

    def test_bad_threshold_refused(self):
        self.assert_code("BAD_THRESHOLD", lambda: analyze([1], threshold="1"))

    def test_bad_top_n_refused(self):
        self.assert_code("BAD_TOP_N", lambda: analyze([1], top_ns=(0,)))

    def test_unknown_exclude_label_refused(self):
        self.assert_code(
            "UNKNOWN_EXCLUDE_LABEL",
            lambda: analyze([("a", 1)], exclude_labels=["burn"]),
        )

    def test_bad_supply_refused(self):
        self.assert_code("BAD_SUPPLY", lambda: analyze([1], total_supply=0))


class TestCli(unittest.TestCase):
    def run_cli(self, argv):
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = main(argv)
        return code, json.loads(buffer.getvalue())

    def test_cli_balances(self):
        code, payload = self.run_cli(
            ["--balances", "30,30,20,20", "--total-supply", "100"]
        )
        self.assertEqual(code, 0)
        self.assertEqual(payload["hhi_points"], "2600.0")
        self.assertEqual(payload["nakamoto"], 2)
        self.assertEqual(payload["basis"], "total_supply")

    def test_cli_refusal_is_json_with_code(self):
        code, payload = self.run_cli(
            ["--balances", "60,60", "--total-supply", "100"]
        )
        self.assertEqual(code, 2)
        self.assertEqual(payload["error"], "EXCEEDS_SUPPLY")


if __name__ == "__main__":
    unittest.main()
