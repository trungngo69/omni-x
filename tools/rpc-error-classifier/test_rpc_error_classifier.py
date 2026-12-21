#!/usr/bin/env python3
"""Fixture tests: real-shaped RPC failures, classified by hand first."""

import unittest

from rpc_error_classifier import (
    NODE_STATE, REVERT, REQUEST_INVALID, SUCCESS, TRANSPORT, UNKNOWN,
    classify, consensus,
)


class SingleObservation(unittest.TestCase):
    def test_http_403_is_transport_not_revert(self):
        c = classify("403 Forbidden", http_status=403)
        self.assertEqual(c.category, TRANSPORT)

    def test_http_429_rate_limit_is_transport(self):
        self.assertEqual(classify("", http_status=429).category, TRANSPORT)

    def test_http_503_is_transport(self):
        self.assertEqual(classify("", http_status=503).category, TRANSPORT)

    def test_execution_reverted_bare(self):
        c = classify("execution reverted: 0x")
        self.assertEqual(c.category, REVERT)

    def test_execution_reverted_with_reason(self):
        c = classify("execution reverted: exact payment required")
        self.assertEqual(c.category, REVERT)

    def test_rpc_code_3_is_revert_even_without_text(self):
        self.assertEqual(classify("", rpc_code=3).category, REVERT)

    def test_revert_beats_http_wrapper(self):
        # Some endpoints wrap a revert in HTTP 500; the chain still answered.
        c = classify("execution reverted", http_status=500)
        self.assertEqual(c.category, REVERT)

    def test_timeout_text_is_transport(self):
        self.assertEqual(
            classify("Read timed out after 12s").category, TRANSPORT)

    def test_connection_reset_is_transport(self):
        self.assertEqual(
            classify("Connection reset by peer").category, TRANSPORT)

    def test_remote_closed_is_transport(self):
        self.assertEqual(
            classify("Remote end closed connection without response").category,
            TRANSPORT)

    def test_block_range_limit_is_request_invalid(self):
        c = classify("exceed maximum block range: 5000")
        self.assertEqual(c.category, REQUEST_INVALID)

    def test_invalid_params_code(self):
        self.assertEqual(classify("", rpc_code=-32602).category,
                         REQUEST_INVALID)

    def test_method_not_found_is_request_invalid(self):
        self.assertEqual(
            classify("the method eth_foo does not exist").category,
            REQUEST_INVALID)

    def test_missing_trie_node_is_node_state(self):
        self.assertEqual(
            classify("missing trie node 9f2c (path ) state 0xab is not available").category,
            NODE_STATE)

    def test_header_not_found_is_node_state(self):
        self.assertEqual(classify("header not found").category, NODE_STATE)

    def test_limit_exceeded_code_is_transport(self):
        self.assertEqual(classify("", rpc_code=-32005).category, TRANSPORT)

    def test_unknown_refuses_to_conclude(self):
        c = classify("something entirely new happened")
        self.assertEqual(c.category, UNKNOWN)
        self.assertIn("do not conclude", c.action)

    def test_success_body(self):
        self.assertEqual(
            classify("0x000000000000000000000000000000000000000000000000000000000000002a",
                     http_status=200).category, SUCCESS)


class Consensus(unittest.TestCase):
    def test_all_transport_is_no_answer(self):
        v = consensus([TRANSPORT, TRANSPORT, TRANSPORT])
        self.assertEqual(v.verdict, "NO_ANSWER")

    def test_two_reverts_confirm(self):
        v = consensus([REVERT, TRANSPORT, REVERT])
        self.assertEqual(v.verdict, "REVERT_CONFIRMED")

    def test_single_revert_needs_confirmation(self):
        v = consensus([REVERT, TRANSPORT, TRANSPORT])
        self.assertEqual(v.verdict, "REVERT_SINGLE")

    def test_success_and_revert_conflict(self):
        v = consensus([SUCCESS, REVERT])
        self.assertEqual(v.verdict, "CONFLICT")

    def test_success_with_transport_is_success(self):
        v = consensus([TRANSPORT, SUCCESS])
        self.assertEqual(v.verdict, "SUCCESS")

    def test_only_request_invalid(self):
        v = consensus([REQUEST_INVALID, REQUEST_INVALID])
        self.assertEqual(v.verdict, "REQUEST_INVALID")

    def test_no_observations_is_no_answer(self):
        self.assertEqual(consensus([]).verdict, "NO_ANSWER")


if __name__ == "__main__":
    unittest.main()
