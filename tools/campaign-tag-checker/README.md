# campaign-tag-checker

**Date:** 2026-12-16
**What it does:** checks a campaign draft against the brief before posting.
Give it the draft plus every required handle, hashtag and link; it reports
exactly which required items are missing from the body.

Campaign scoring usually matches tags in the post itself. A post can read
perfectly and still not count because one handle was mistyped, dropped in an
edit, or left in a reply instead of the main post. This tool turns that
last-minute eyeball check into a command with an exit code.

## Run

```bash
python3 campaign_tag_checker.py draft.txt \
  --handle @ExampleLabs \
  --hashtag '#BuildInPublic' \
  --link https://example.com/quest
```

```text
missing from draft:
- #BuildInPublic
```

Use `-` as the draft path to read from stdin. Add `--json` for
machine-readable output. Exit code is 0 when every required item is present,
1 when something is missing, 2 for invalid input, so it can gate a posting
script or a pre-submission checklist.

## Matching rules

| Item | Rule |
| --- | --- |
| Handle | Case-insensitive whole token: `@ExampleLabsX` does not satisfy `@ExampleLabs` |
| Hashtag | Case-insensitive whole token: `#BuildInPublic2026` does not satisfy `#BuildInPublic` |
| Link | Verbatim, except one trailing slash is ignored on either side |

The whole-token rule is the point. A substring check would happily pass a
draft that tags the wrong account, which is exactly the failure this tool
exists to catch.

## Tests

```bash
python3 -m unittest test_campaign_tag_checker
```

Nine tests cover the happy path, case-insensitivity, the wrong-account and
longer-hashtag traps, trailing-slash links, and mixed present/missing
reporting.

## Limits

It checks presence, not quality: it cannot tell whether the post follows the
brief, whether the account is the official one, or whether the platform's
scorer reads the body the same way. Verify the required items against the
official brief, and check the live post once more before submitting any form
that asks for the post link.

Original OMNI X code, written 2026-12-16 from our own campaign workflow.
No external code or text was reused.
