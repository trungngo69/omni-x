# rpc-error-classifier

Separate "the RPC would not talk to me" from "the contract
reverted" before either one gets written into a log.

Added 2026-12-21. A failed `eth_call` has at least four different
causes that look alike in a terminal and mean opposite things:

- `TRANSPORT`: HTTP 403/429/5xx, timeout, connection reset, rate
  limit. The request may never have reached a node. This says
  nothing about the contract: not closed, not missing a getter,
  not dead. Retry on another endpoint.
- `REVERT`: the node executed the call and the EVM reverted
  (`execution reverted`, JSON-RPC code 3, `Error(string)` /
  `Panic(uint256)` selectors). This is an answer from the chain.
- `REQUEST_INVALID`: bad params, unknown method, block range too
  wide. Fix the request; retrying it unchanged elsewhere proves
  nothing, and the contract is not to blame.
- `NODE_STATE`: missing trie node, header not found, pruned
  state. Retry on a fuller node; still not a contract answer.
- `UNKNOWN`: no rule matched. Refuse to conclude anything and
  re-read the raw output.

The expensive failure is recording a transport error as a chain
fact: a mint marked closed, a getter marked absent, a pool marked
dead, when all that happened was congestion on one endpoint.

## Usage

```bash
python3 rpc_error_classifier.py --http-status 403
python3 rpc_error_classifier.py --text 'execution reverted: 0x'
python3 rpc_error_classifier.py \
    --observation 'rpc-a|http=403' \
    --observation 'rpc-b|execution reverted: 0x' \
    --observation 'rpc-c|Read timed out'
```

```text
rpc-a: TRANSPORT (HTTP 403 from the endpoint/edge, before any EVM answer)
rpc-b: REVERT (execution reverted reported by the node)
rpc-c: TRANSPORT (matched /timed? ?out|deadline exceeded/)
CONSENSUS: REVERT_SINGLE -- one revert only; confirm on another endpoint before acting
```

Exit code is 0 only when the chain actually answered (`REVERT`,
`SUCCESS`, or a confirmed consensus), 1 otherwise. Add `--json`
for a machine-readable verdict.

## Consensus across endpoints

One endpoint is not evidence. Combining observations of the same
call:

- `REVERT_CONFIRMED`: two or more independent endpoints reverted
  and none succeeded. Act on it.
- `REVERT_SINGLE`: exactly one revert, the rest transport/state.
  Suggestive only; confirm before acting.
- `CONFLICT`: a success and a revert for the same call. The
  endpoints disagree (block height, state); neither answer wins
  by default.
- `NO_ANSWER`: only transport/state/unknown. The chain never
  answered. Conclude nothing.
- `REQUEST_INVALID`: every answering endpoint blamed the request.
- `SUCCESS`: at least one success, no revert.

## Rules worth knowing

- A revert wrapped in HTTP 500 is still a revert: the chain
  answered, whatever the wrapper status says. Revert wording and
  code 3 are checked before HTTP status.
- HTTP 403 from a public endpoint is classified transport, not
  permission: it is an edge/WAF/rate decision made before any EVM
  execution, so it cannot testify about the contract.
- Text rules are ordered, first match wins, revert wording first,
  so a long node message containing `execution reverted` is never
  swallowed by a looser pattern.

## Limits

- Classification is only as good as the text/status/code fed in.
  A bare exception name with no message can land in `UNKNOWN`,
  which is the intended refusal, not a gap to paper over.
- `REVERT` says the call reverted, not why. Decoding the reason
  (custom errors, exact-payment amounts) is a separate step, and
  a wrong argument value can manufacture a revert that looks like
  a contract fault.
- Endpoints behind the same provider are not independent;
  `REVERT_CONFIRMED` assumes the observations really came from
  different infrastructure.
- No network calls, no wallet interaction, standard library only.

## Source

JSON-RPC error codes (`-32601` method not found, `-32602` invalid
params, `-32005` limit exceeded) and the error-object shape:
EIP-1474, "Remote procedure call specification",
https://eips.ethereum.org/EIPS/eip-1474, checked 2026-12-21. The
specification is released under CC0. Code 3 as the de-facto
`eth_call` execution-reverted code is the long-standing client
convention documented alongside those codes. Implementation here
is original; no code was copied.

## Tests

```bash
python3 -m unittest test_rpc_error_classifier -v
```

25 tests: 403/429/503 as transport, bare and reasoned reverts,
code 3, a revert wrapped in HTTP 500, timeout/reset/remote-closed
wording, block-range and invalid-params as request faults, missing
trie node and header-not-found as node state, unknown refusing to
conclude, and every consensus verdict including success-vs-revert
conflict.
