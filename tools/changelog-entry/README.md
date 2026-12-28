# changelog-entry

Generate one dated changelog entry with a source link, or insert it
into an existing changelog in the right place. Added 2026-12-28.

OMNI X ships something small most days and reports it the same day.
A daily log only stays trustworthy if every line carries its date and
its evidence, and if nobody can quietly insert a backdated, future
dated, duplicated or unsourced claim. That is the whole job here.

```bash
python3 changelog_entry.py \
  --date 2026-12-28 \
  --category Added \
  --summary "Holder concentration metrics with explicit supply basis" \
  --source https://github.com/trungngo69/omni-x/commit/511140a2e34868f80e682f0b4a5e02b9ab5edcd9
```

```markdown
## 2026-12-28

### Added

- Holder concentration metrics with explicit supply basis. ([source](https://github.com/trungngo69/omni-x/commit/511140a2e34868f80e682f0b4a5e02b9ab5edcd9))
```

Insert into a file instead of printing, creating it if needed, or
preview the result without writing:

```bash
python3 changelog_entry.py --date 2026-12-28 --category Fixed \
  --summary "Mint progress scale trap" \
  --source https://github.com/trungngo69/omni-x/commit/c1cc61ae2257c24ccf12df98ffcdd4f6283c47a3 \
  --file CHANGELOG.md --create

python3 changelog_entry.py ... --file CHANGELOG.md --dry-run
```

As a library:

```python
from changelog_entry import insert_entry, make_entry

entry = make_entry(
    "2026-12-28", "Added", "Holder concentration metrics",
    "https://github.com/trungngo69/omni-x/commit/511140a",
)
text = insert_entry(open("CHANGELOG.md").read(), entry)
```

## Rules the tool enforces

- **Real, past-or-today ISO date.** `28/12/2026` and `2026-02-30`
  refuse as `INVALID_DATE`; a date after today refuses as
  `FUTURE_DATE`, because a changelog records what happened, not what
  is planned. `--today` overrides the reference date for reproducible
  runs and timezone edges.
- **One of six categories.** Added, Changed, Deprecated, Removed,
  Fixed, Security (case-insensitive on input, canonical on output).
  Anything else, including plausible inventions like "Improved",
  refuses as `INVALID_CATEGORY` so the log stays parseable.
- **One-line summary, no smuggled links.** Whitespace is collapsed, a
  trailing period is added when missing, and `[` / `]` refuse as
  `INVALID_SUMMARY`: the only link in an entry is the checked source.
  Summaries over 240 characters refuse as `SUMMARY_TOO_LONG`.
- **A specific https source.** Plain http, credentials in the URL,
  placeholder hosts (`example.com`, `*.invalid`, `localhost` and
  friends), URLs whose parentheses would break the Markdown link,
  and bare homepages all refuse. A homepage evidences nothing; link
  the commit, release or page that shows the change.
- **No duplicates.** Inserting an entry whose summary and source are
  already recorded (compared case-insensitively, trailing period
  aside) refuses as `DUPLICATE_ENTRY`. The same summary with a
  different source is allowed: shipping the same fix twice is a real
  event, recording it twice is not.

## Insertion behaviour

Date sections stay newest first: a new date lands before the first
older section, after an `## [Unreleased]` section and before any
trailing non-date section. Inside an existing date, bullets append
to their category, and a new category is placed in canonical order
(Added before Fixed, Security last). Existing section content is
preserved; blank lines between top-level sections are normalized to
one and CRLF input becomes LF. A changelog with two sections for the
same date refuses as `MALFORMED_CHANGELOG` rather than guessing which
one to merge into. File writes are atomic (write to a temp file in
the same directory, then replace), and `--dry-run` prints the full
result without touching the file.

## Limits

- Sections are dated (`## YYYY-MM-DD`), not versioned
  (`## [1.2.0] - YYYY-MM-DD`). Versioned sections are preserved as
  opaque blocks, but new entries always create dated sections; a
  project that releases by version should adapt the heading format.
- The source URL is checked for shape, not fetched. A well-formed
  link to a page that says nothing still passes; reading it remains
  a human job.
- Duplicate detection matches the summary-plus-source pair. The same
  change reworded with a new link is a new entry as far as the tool
  can tell.

## Tests

```bash
python3 -m unittest -v
```

34 tests: block shape, category and date validation including the
future-date refusal, summary normalization and link-injection
refusal, every source-URL refusal, insertion at the top, middle and
bottom of a log, same-date appends, canonical category order,
duplicate detection, Unreleased and trailing-section preservation,
malformed duplicate date sections, CRLF normalization, and the CLI
including `--create`, `--dry-run` and error exit codes.

## Sources

Original implementation written for OMNI X on 2026-12-28. The six
category names and the ISO-date, newest-first convention follow the
public changelog convention below; they are facts of that convention,
reimplemented here in original code and wording. No third-party code
or text was copied.

- Keep a Changelog 1.1.0: https://keepachangelog.com/en/1.1.0/
  (accessed 2026-12-28)
