# weekly-index

Generate a weekly index of shipped tools and notes, refusing any
entry whose link is dead. Added 2026-12-29.

OMNI X ships something small most days. A weekly index is the page a
reader trusts to find that work again, so it must not list planned
work as shipped, borrow an item from another week, or link to a path
that no longer exists. This tool checks all three before it writes
anything, and the generated index must pass its own link check.

The first index it produced is
[docs/weekly/2026-W52.md](../../docs/weekly/2026-W52.md), covering
2026-12-21 to 2026-12-27.

```bash
python3 weekly_index.py \
  --entries entries.json \
  --week-of 2026-12-23 \
  --known-paths repo-paths.txt \
  --out docs/weekly/2026-W52.md
```

`entries.json` is a list of objects with `date`, `title`, `summary`
and exactly one of `path` (repository-relative) or `url` (https):

```json
[
  {"date": "2026-12-27", "title": "holder-concentration",
   "path": "tools/holder-concentration",
   "summary": "Top-N share, HHI, Gini and Nakamoto coefficient."}
]
```

Link-check an existing index instead of generating one:

```bash
python3 weekly_index.py --check docs/weekly/2026-W52.md \
  --known-paths repo-paths.txt
```

## Rules the tool enforces

- **ISO week, Monday to Sunday.** `--week-of` takes any date in the
  target week; the label comes from `date.isocalendar()`. An entry
  dated outside that week refuses as `OUT_OF_WEEK`, and a future
  date refuses as `FUTURE_DATE` (`--today` overrides the reference
  date for reproducible runs).
- **No dead links.** A `path` entry must exist in the known tree
  (`--known-paths`, one repository path per line, e.g. from a
  `git ls-tree` listing) or on disk under `--root`; otherwise it
  refuses as `DEAD_LINK`. Paths with `..`, a leading `/`, backslashes
  or a scheme refuse as `INVALID_PATH`.
- **External links are https only**, with no embedded credentials
  (`CREDENTIAL_IN_URL`) and no placeholder hosts such as
  `example.com` (`PLACEHOLDER`). With `--check-urls`, each https
  link is HEAD-checked: 404/410 is `DEAD_LINK`, and a check that
  itself fails is `LINK_UNVERIFIED` rather than a silent pass.
- **Exactly one target.** Both or neither of `path`/`url` refuses as
  `TARGET_AMBIGUOUS`; unknown JSON fields refuse as `UNKNOWN_FIELD`
  so a typo cannot drop a link unnoticed.
- **No duplicates, no filler.** A repeated title or target refuses
  as `DUPLICATE`; TODO-style summaries refuse as `PLACEHOLDER`;
  markdown link syntax inside a title or summary refuses as
  `LINK_INJECTION`. Pipes in summaries are escaped for the table.
- **Sorted, relative, self-checked.** Entries render oldest first
  with links relative to `--index-dir` (default `docs/weekly`), and
  the rendered text is link-checked again before it is written.

## Tests

```bash
python3 -m unittest -v
```

23 tests cover week bounds and labels, out-of-week and future
refusals, dead and traversing paths, URL rules with an injected
status checker, duplicates, placeholders, injection, rendering, and
link-checking an existing index.

## Sources

Written from scratch for OMNI X on 2026-12-29. Patterns consulted:
ISO 8601 week dates as implemented by Python's
`datetime.date.isocalendar` (Python standard library documentation,
https://docs.python.org/3/library/datetime.html, checked
2026-12-29), and inline link syntax from the CommonMark
specification (https://spec.commonmark.org/, checked 2026-12-29).
No code or text was copied from either source.
