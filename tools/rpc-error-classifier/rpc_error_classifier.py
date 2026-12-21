#!/usr/bin/env python3
"""Classify an EVM JSON-RPC failure before drawing a conclusion from it.

The expensive mistake this guards against: a transport failure (HTTP
403, a timeout, a reset connection, a rate limit) read as if the
contract answered. It did not. "The RPC would not talk to me" and
"the contract reverted" lead to opposite actions -- retry on another
endpoint versus record the call as refused -- and confusing them
writes false facts into a log: a mint marked closed, a getter marked
missing, a pool marked dead, when all that happened was congestion.

Categories
----------
TRANSPORT        The request may never have reached a node, or the
                 node/edge refused to serve it. Says nothing about
                 the contract. Retry on another endpoint.
REVERT           The node executed the call and the EVM reverted.
                 This is an answer from the chain.
REQUEST_INVALID  The node rejected the request itself (bad params,
                 unknown method, range too wide). Fix the request;
                 retrying it unchanged elsewhere proves nothing.
NODE_STATE       The node lacks the state asked for (pruned/archive,
                 missing trie node, header not found). Retry on a
                 fuller node; not a contract answer.
UNKNOWN          No rule matched. Refuse to conclude anything.

Consensus across endpoints is a separate step: one REVERT among
transport failures is suggestive, two independent REVERTs with no
success is confirmation, and any success next to a REVERT means the
endpoints disagree (different block heights, different state) and
the honest verdict is CONFLICT, not whichever answer was wanted.

No network calls. Standard library only.
"""

import argparse
import json
import re
import sys
from dataclasses import dataclass, field

TRANSPORT = "TRANSPORT"
REVERT = "REVERT"
REQUEST_INVALID = "REQUEST_INVALID"
NODE_STATE = "NODE_STATE"
SUCCESS = "SUCCESS"
UNKNOWN = "UNKNOWN"

# HTTP statuses that describe the pipe, not the chain. 403 from a
# public endpoint is almost always an edge/WAF/rate decision; the
# request was refused before any EVM execution could happen.
_TRANSPORT_HTTP = {401, 403, 408, 425, 429, 500, 502, 503, 504}

# JSON-RPC / EIP-1474 codes. Code 3 is the de-facto eth_call revert.
_CODE_CATEGORY = {
    3: REVERT,
    -32700: REQUEST_INVALID,   # parse error
    -32600: REQUEST_INVALID,   # invalid request
    -32601: REQUEST_INVALID,   # method not found
    -32602: REQUEST_INVALID,   # invalid params
    -32603: TRANSPORT,         # internal error: node-side, retry elsewhere
    -32000: REQUEST_INVALID,   # invalid input (but see text rules first)
    -32001: NODE_STATE,        # resource not found
    -32002: NODE_STATE,        # resource unavailable
    -32004: REQUEST_INVALID,   # method not supported
    -32005: TRANSPORT,         # limit exceeded (rate/size)
}

# Ordered text rules: first match wins. Revert wording is checked
# before generic node wording so "execution reverted" inside a long
# node message is never swallowed by a looser pattern.
_TEXT_RULES = [
    (REVERT, r"execution reverted"),
    (REVERT, r"\brevert(ed)?\b.*\b(reason|with)\b"),
    (REVERT, r"0x08c379a0"),          # Error(string) selector
    (REVERT, r"0x4e487b71"),          # Panic(uint256) selector
    (NODE_STATE, r"missing trie node"),
    (NODE_STATE, r"header not found"),
    (NODE_STATE, r"block not found"),
    (NODE_STATE, r"state (is )?not available|pruned|archive (node|data)"),
    (REQUEST_INVALID, r"exceed(s|ed)? (maximum )?block range"),
    (REQUEST_INVALID, r"invalid (params|argument|address|hex|block)"),
    (REQUEST_INVALID, r"method .{0,40}(not found|not supported|does not exist)"),
    (REQUEST_INVALID, r"too many (results|logs)|response size exceeded"),
    (TRANSPORT, r"rate limit|too many requests|throttl"),
    (TRANSPORT, r"timed? ?out|deadline exceeded"),
    (TRANSPORT, r"connection (reset|closed|refused|aborted)|remote end closed"),
    (TRANSPORT, r"broken pipe|eof occurred|unexpected eof"),
    (TRANSPORT, r"name or service not known|temporary failure in name resolution|dns"),
    (TRANSPORT, r"service unavailable|bad gateway|gateway time-?out"),
    (TRANSPORT, r"forbidden|cloudflare|access denied"),
]

_ACTIONS = {
    TRANSPORT: "retry on another endpoint; conclude nothing about the contract",
    REVERT: "the chain answered: record the revert (confirm on a second endpoint before acting on it)",
    REQUEST_INVALID: "fix the request; do not retry it unchanged and do not blame the contract",
    NODE_STATE: "retry on a node with fuller state; not a contract answer",
    SUCCESS: "the call returned a value",
    UNKNOWN: "unclassified: re-read raw output, do not conclude",
}


@dataclass
class Classification:
    category: str
    reason: str
    action: str


def classify(text="", http_status=None, rpc_code=None):
    """Classify one failed (or successful) RPC observation."""
    body = (text or "").strip()
    low = body.lower()

    if rpc_code == 3 or "execution reverted" in low:
        return Classification(REVERT, "execution reverted reported by the node",
                              _ACTIONS[REVERT])
    if http_status is not None and http_status in _TRANSPORT_HTTP:
        return Classification(
            TRANSPORT,
            "HTTP %d from the endpoint/edge, before any EVM answer" % http_status,
            _ACTIONS[TRANSPORT])
    for category, pattern in _TEXT_RULES:
        if re.search(pattern, low):
            return Classification(category, "matched /%s/" % pattern,
                                  _ACTIONS[category])
    if rpc_code is not None and rpc_code in _CODE_CATEGORY:
        category = _CODE_CATEGORY[rpc_code]
        return Classification(category, "JSON-RPC code %d" % rpc_code,
                              _ACTIONS[category])
    if http_status is not None and 200 <= http_status < 300 and body:
        return Classification(SUCCESS, "HTTP %d with a body" % http_status,
                              _ACTIONS[SUCCESS])
    return Classification(UNKNOWN, "no rule matched", _ACTIONS[UNKNOWN])


@dataclass
class Consensus:
    verdict: str
    counts: dict = field(default_factory=dict)
    detail: str = ""


def consensus(categories):
    """Combine per-endpoint categories for the same call.

    Verdicts: REVERT_CONFIRMED (>=2 reverts, no success),
    REVERT_SINGLE (exactly 1 revert, rest transport/state),
    CONFLICT (a success and a revert for the same call),
    NO_ANSWER (only transport/state/unknown -- the chain never
    answered), REQUEST_INVALID (every answer blamed the request),
    SUCCESS (at least one success, no revert).
    """
    counts = {}
    for c in categories:
        counts[c] = counts.get(c, 0) + 1
    if not categories:
        return Consensus("NO_ANSWER", counts, "no observations supplied")
    reverts = counts.get(REVERT, 0)
    successes = counts.get(SUCCESS, 0)
    if reverts and successes:
        return Consensus("CONFLICT", counts,
                         "endpoints disagree; check block height/state before concluding")
    if reverts >= 2:
        return Consensus("REVERT_CONFIRMED", counts,
                         "%d independent endpoints reverted, none succeeded" % reverts)
    if reverts == 1:
        return Consensus("REVERT_SINGLE", counts,
                         "one revert only; confirm on another endpoint before acting")
    if successes:
        return Consensus("SUCCESS", counts, "call returned a value, no revert seen")
    if counts.get(REQUEST_INVALID, 0) and not (
            counts.get(TRANSPORT, 0) or counts.get(NODE_STATE, 0)):
        return Consensus("REQUEST_INVALID", counts,
                         "every answering endpoint blamed the request itself")
    return Consensus("NO_ANSWER", counts,
                     "no endpoint produced a chain answer; retry elsewhere, conclude nothing")


def _parse_observation(spec):
    """'label|http=403|code=3|free text' -> (label, Classification)."""
    parts = spec.split("|")
    label = parts[0].strip() or "rpc"
    http_status = None
    rpc_code = None
    text_bits = []
    for part in parts[1:]:
        part = part.strip()
        if part.startswith("http="):
            http_status = int(part[5:])
        elif part.startswith("code="):
            rpc_code = int(part[5:])
        elif part:
            text_bits.append(part)
    if len(parts) == 1:
        text_bits = [spec]
        label = "rpc"
    return label, classify(" ".join(text_bits), http_status, rpc_code)


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Classify EVM JSON-RPC failures: transport vs revert "
                    "vs bad request vs missing node state.")
    parser.add_argument("--text", default="", help="error text from one call")
    parser.add_argument("--http-status", type=int, default=None)
    parser.add_argument("--rpc-code", type=int, default=None)
    parser.add_argument(
        "--observation", action="append", default=[],
        help="repeatable: 'label|http=403|code=3|error text' per endpoint; "
             "with 2+ observations a consensus verdict is printed")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    if args.observation:
        rows = [_parse_observation(s) for s in args.observation]
        result = consensus([c.category for _, c in rows])
        if args.json:
            print(json.dumps({
                "observations": [
                    {"label": label, "category": c.category,
                     "reason": c.reason, "action": c.action}
                    for label, c in rows],
                "consensus": {"verdict": result.verdict,
                              "counts": result.counts,
                              "detail": result.detail},
            }, indent=2))
        else:
            for label, c in rows:
                print("%s: %s (%s)" % (label, c.category, c.reason))
            print("CONSENSUS: %s -- %s" % (result.verdict, result.detail))
        return 0 if result.verdict in (
            "REVERT_CONFIRMED", "SUCCESS") else 1

    if not args.text and args.http_status is None and args.rpc_code is None:
        parser.error("supply --text, --http-status, --rpc-code, or --observation")
    c = classify(args.text, args.http_status, args.rpc_code)
    if args.json:
        print(json.dumps({"category": c.category, "reason": c.reason,
                          "action": c.action}, indent=2))
    else:
        print("%s: %s" % (c.category, c.reason))
        print("action: %s" % c.action)
    return 0 if c.category in (REVERT, SUCCESS) else 1


if __name__ == "__main__":
    sys.exit(main())
