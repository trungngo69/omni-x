# commit-message-check

Check a commit message before it is pushed: conventional shape,
length caps, wording that says something, and a scan that refuses
secret material and full wallet addresses. Added 2026-12-31.

A commit message is the one part of a push that can never be taken
back. Files can be deleted in the next commit; a leaked key or a
wallet address in a message stays in the history and in every clone
forever. This checker runs before the push and reports every problem
it finds in one pass, each with a stable refusal code.

```bash
python3 commit_message_check.py -m "feat(tools): add holder concentration tool"
python3 commit_message_check.py message.txt
git log -1 --format=%B | python3 commit_message_check.py --json
```

Exit code is 0 when the message passes and 1 when it is refused, so
it drops into a `commit-msg` hook or a pre-push script unchanged.

## Rules the tool enforces

- **Conventional shape.** `<type>[optional scope][!]: <description>`
  with type one of `feat`, `fix`, `docs`, `style`, `refactor`,
  `perf`, `test`, `build`, `ci`, `chore`, `revert`
  (`MISSING_TYPE`, `UNKNOWN_TYPE`). Scope is lowercase words joined
  by `.`, `_`, `/` or `-` (`INVALID_SCOPE`), and exactly one space
  follows the colon (`MISSING_SPACE_AFTER_COLON`).
- **Length caps.** Subject at most 72 characters
  (`SUBJECT_TOO_LONG`), description at least 8
  (`DESCRIPTION_TOO_SHORT`), body lines at most 100 characters with
  URL lines exempt because they cannot be wrapped
  (`BODY_LINE_TOO_LONG`). A blank line must separate subject and
  body (`MISSING_BLANK_LINE`).
- **Wording that says something.** Lowercase start, no trailing
  period, no TODO/WIP-style placeholders, and no content-free
  descriptions such as "update code" or "minor fixes"
  (`DESCRIPTION_CAPITALIZED`, `DESCRIPTION_TRAILING_PERIOD`,
  `PLACEHOLDER`, `VAGUE_DESCRIPTION`).
- **Breaking changes explain themselves.** A `!` marker without a
  `BREAKING CHANGE: ...` footer refuses as
  `BREAKING_FOOTER_MISSING`; the footer alone is accepted and marks
  the report breaking.
- **No secrets, no wallets.** The whole message, body and footers
  included, is scanned for 64-hex private keys, provider token
  shapes (GitHub, OpenAI-style, AWS, Slack, bearer tokens), labelled
  assignments such as `password = ...` or `seed phrase: ...`, and
  PEM private-key blocks (`SECRET_DETECTED`), plus full
  `0x` + 40-hex addresses (`WALLET_ADDRESS`). Patterns are specific
  on purpose: a bare 40-hex git SHA in the body passes, because it
  is neither a wallet nor a key.
- **Merge subjects** refuse as `MERGE_SUBJECT` unless
  `--allow-merge` is given, so an auto-generated merge line is a
  deliberate choice rather than a default.

## Limits

The scan is a safety net, not a proof. It cannot recognise a seed
phrase written as bare words with no label, a Solana address (a
base58 string is indistinguishable from other identifiers), or a
secret split across lines. It also judges form, not truth: a
well-formed message can still describe the change wrongly.

## Source

The type/scope/description shape follows the Conventional Commits
1.0.0 specification, https://www.conventionalcommits.org/en/v1.0.0/
(licence CC BY 3.0, checked 2026-12-31). The length caps, wording
rules and the secret/wallet scan are OMNI X house rules. The code
and wording here are original; nothing was copied from the spec.

## Tests

```bash
python3 -m unittest -v
```

31 tests cover valid shapes (scope, body, breaking footer, long URL
lines, bare git SHAs), every refusal code, reporting all problems in
one pass, and secret/wallet detection in subject and body alike.
