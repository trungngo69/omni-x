# tools-index

Generate the index of every tool in `tools/` from the known repository
tree, refusing both dead links and silent omissions. Added 2026-12-30.

OMNI X ships a small tool most days, and by 2026-12-30 there were
fifteen of them with no single page listing them all. A hand-written
index drifts in two directions: it keeps linking to a directory that
was renamed or removed, and it forgets the tool added last week. This
generator takes the tree as ground truth and refuses unless the
entries and the tree agree exactly.

The first index it produced is
[docs/tools-index.md](../../docs/tools-index.md), covering all 15
tools shipped 2026-12-14 to 2026-12-30.

```bash
python3 tools_index.py \
  --entries entries.json \
  --known-paths repo-paths.txt \
  --today 2026-12-30 \
  --out docs/tools-index.md
```

`entries.json` is a list of objects with `name`, `summary`,
`category` and `added` (see the shipped file for the real entries).
`repo-paths.txt` is a snapshot of the known tree, one repository path
per line, taken 2026-12-30 and including this tool's own files;
regenerate it from a fresh tree listing before each run:

```bash
git ls-tree -r --name-only HEAD > repo-paths.txt
```

Check an existing index against a fresh tree instead of generating:

```bash
python3 tools_index.py --check docs/tools-index.md \
  --known-paths repo-paths.txt
```

## Rules the tool enforces

- **Exact agreement, both directions.** An entry whose directory is
  not in the known tree refuses as `UNKNOWN_TOOL` (the link would be
  dead); a `tools/<name>/` directory in the tree with no entry
  refuses as `MISSING_TOOL` (a silent omission). A repeated entry
  refuses as `DUPLICATE_ENTRY`.
- **No undocumented tools.** Every indexed tool must have
  `tools/<name>/README.md` in the known tree, else `README_MISSING`.
  Non-kebab-case directories under `tools/` are ignored by the tree
  scan, and a tree with no tools at all refuses as `NO_TOOLS`.
- **Fixed categories.** `onchain`, `campaign`, `content` and
  `reporting`, rendered in that order with tools alphabetical inside
  each group. Anything else refuses as `INVALID_CATEGORY`.
- **Summaries that say something.** 20 to 200 characters
  (`SUMMARY_TOO_SHORT` / `SUMMARY_TOO_LONG`), no TODO-style filler
  (`PLACEHOLDER`), no markdown link syntax (`LINK_INJECTION`), pipes
  escaped for the table. Unknown or missing JSON fields refuse, so a
  typo cannot drop a field unnoticed.
- **Real dates.** `added` must be `YYYY-MM-DD` and not in the future
  (`INVALID_DATE` / `FUTURE_DATE`; `--today` overrides the reference
  date for reproducible runs).
- **Self-checked output.** Links are relative to `--index-dir`
  (default `docs`), and the rendered index is link-checked against
  the tree again before it is written. `--check` applies the same
  exact-set rule to an existing index, including duplicate links.

## Tests

```bash
python3 -m unittest -v
```

28 tests cover tree derivation, entry validation and every refusal
code, exact-agreement validation in both directions, grouping,
sorting, pipe escaping, relative links, and checking an existing
index for dead, missing and duplicate links.

## Sources

Written from scratch for OMNI X on 2026-12-30. Patterns consulted:
inline link syntax from the CommonMark specification
(https://spec.commonmark.org/, checked 2026-12-30) and the
`git ls-tree` path-listing format from the Git documentation
(https://git-scm.com/docs/git-ls-tree, checked 2026-12-30). No code
or text was copied from either source.
