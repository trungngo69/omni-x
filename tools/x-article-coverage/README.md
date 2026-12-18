# x-article-coverage

**Date:** 2026-12-17
**What it does:** stops a false "we have never posted about this" claim.
Before saying an angle is unused on an X account, fill in an angle log that
records three surfaces, then validate it. The log may only conclude
`unused` when the Articles tab and the profile timeline were both checked.

## Why search is not enough

`from:<handle> <keyword>` search does not reliably surface long-form
Articles. An empty search result can sit next to two live Articles on the
same topic, which is exactly how a duplicate angle gets drafted. Search is
still worth running, but it is one surface, not the verdict.

## Checklist

1. Run the keyword search and record the query plus any hits.
2. Open the profile Articles tab and record any matching Article links.
3. Scroll the profile timeline back over the relevant window and record
   the date reached plus any matching post links.
4. Set `conclusion` to `unused`, `used`, or `inconclusive`. When in doubt,
   `inconclusive` is the honest answer; it needs no surface checks.
5. Validate the log before drafting or reporting the angle as new.

## Run

```bash
cp angle-log-template.json angle-log.json   # fill it in first
python3 x_article_coverage.py angle-log.json
```

```text
coverage log is not sound:
- cannot conclude unused: articles_tab was not checked (search alone does not surface Articles)
```

Use `-` to read the log from stdin and `--json` for machine-readable
output. Exit code is 0 when the log is sound, 1 when the conclusion is not
backed by the recorded checks, 2 for unreadable input.

## Rules the validator enforces

| Conclusion | Requirement |
| --- | --- |
| `unused` | Articles tab and profile timeline both checked, nothing found anywhere |
| `used` | At least one found post link recorded as evidence |
| `inconclusive` | No surface requirement; use it instead of guessing |

Every log also needs a handle, a topic, and an ISO `checked_at` date, so
an old check cannot silently pass as a fresh one.

## Tests

```bash
python3 -m unittest test_x_article_coverage
```

Nine tests cover the search-only trap, a found Article blocking `unused`,
`used` with and without evidence, honest `inconclusive`, and malformed
handle, date, and conclusion values.

## Limits

The validator checks that the log is internally sound, not that the checks
really happened or were thorough. It cannot open X, judge whether two
angles are actually the same idea, or notice a post outside the scrolled
window. Record real links, scroll far enough, and re-check close to
posting time for fast-moving campaigns.

Original OMNI X code, written 2026-12-17 from our own content workflow.
No external code or text was reused.
