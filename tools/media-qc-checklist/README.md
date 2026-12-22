# media-qc-checklist

Gate a campaign image or video before it ships, on recorded
evidence only. An unchecked item is not a passed item.

Added 2026-12-22. Two delivery failures motivate this tool:

- **A revision reuses the live filename.** Chat apps, CDNs and
  platforms cache by name, so new bytes under an old name may
  never be seen: the reviewer approves a version the audience
  never gets, or the audience sees one nobody approved. Every
  revision gets a fresh versioned name,
  `<slug>-<YYYY-MM-DD>-v<N>.<ext>`, and reusing a name that was
  already sent or uploaded is a failure even when the name is
  perfectly formed.
- **A checklist item passes because nobody marked it failed.**
  Rendered text nobody read letter by letter, a logo assumed real
  when it was redrawn by a generator, an aspect ratio assumed
  from the brief. Here missing evidence is `UNKNOWN`, and
  `UNKNOWN` blocks `READY` exactly like `FAIL`.

## Usage

Build the next filename:

```bash
python3 media_qc_checklist.py --name "Aurora Launch" \
    --date 2026-12-22 --version 3 --ext png
# aurora-launch-2026-12-22-v3.png
```

Check a name against the names already used:

```bash
python3 media_qc_checklist.py \
    --check-filename aurora-launch-2026-12-22-v3.png \
    --existing aurora-launch-2026-12-22-v2.png
```

Evaluate a QC spec (JSON) before shipping:

```json
{
  "filename": "aurora-launch-2026-12-22-v3.png",
  "existing_names": ["aurora-launch-2026-12-22-v2.png"],
  "expected_text": ["Aurora is live", "Trade from one balance"],
  "rendered_text": "Aurora is live\nTrade from one balance",
  "logo_required": true,
  "logo_is_real_asset": true,
  "expected_aspect": "16:9",
  "actual_size": [1600, 900],
  "viewed_small": true
}
```

```bash
python3 media_qc_checklist.py --spec qc.json
```

```text
PASS    filename: aurora-launch-2026-12-22-v3.png is a fresh versioned name
PASS    rendered-text: all 2 expected string(s) read back exactly
PASS    no-placeholder: no placeholder wording in rendered text
PASS    no-em-dash: no em/en dash in rendered text
PASS    logo: real supplied logo asset placed
PASS    aspect-ratio: measured 1600x900 against expected 16:9
PASS    viewed-small: inspected at small size
VERDICT: READY
```

Exit code is 0 only on `READY` (or a passing filename check).
Add `--json` for a machine-readable verdict.

## What each item demands

- `filename`: versioned form, a real calendar date, a delivery
  extension (`png`, `jpg`, `jpeg`, `webp`, `mp4`, `mov`), and
  not in `existing_names`.
- `rendered-text`: every `expected_text` string found exactly in
  `rendered_text`, the transcription read off the rendered asset
  letter by letter. One wrong word fails; "close enough" is how
  a typo ships. Whitespace is normalised, wording is not.
- `no-placeholder`: no lorem/ipsum/TODO-style wording rendered.
- `no-em-dash`: rendered copy uses plain hyphens or commas.
- `logo`: when the brief requires a logo, somebody must record
  that the placed logo is the real supplied asset, not a
  generator's redraw or lookalike. Unrecorded is `UNKNOWN`.
- `aspect-ratio`: measured pixel size cross-multiplied against
  the expected ratio, exact integer arithmetic, no float drift.
  1599x900 is not 16:9 and fails.
- `viewed-small`: the asset was inspected at the size the
  audience will actually see it, where thin text and weak
  contrast disappear.

## Limits

- The tool never looks at pixels. It cannot tell whether the
  transcription is honest, the logo truly is the real file, or
  the small-size viewing really happened. What it removes is the
  silent default: shipping now requires writing each check down,
  and a skipped check blocks instead of passing.
- `existing_names` is only as complete as the list supplied.
  Keep it from the first revision, not from memory at the last.
- Slug folding is ASCII-only: a title with no Latin letters at
  all is refused rather than transliterated badly. Give such an
  asset an explicit Latin slug.
- No network calls, standard library only.

## Source

Date form is ISO 8601 (`YYYY-MM-DD`):
https://www.iso.org/iso-8601-date-and-time-format.html, checked
2026-12-22. The filename scheme, checklist items and
evidence-or-unknown rule are OMNI X's own, written from delivery
lessons; no code or text was copied from any source.

## Tests

```bash
python3 -m unittest test_media_qc_checklist -v
```

21 tests: slug folding and refusal, filename building with
impossible dates and bad versions refused, reused-name failure,
unversioned/uppercase/path names failing, complete evidence
reaching `READY`, missing evidence staying `UNKNOWN` and
blocking, exact rendered-text matching, placeholder and em-dash
failures, redrawn versus unrecorded logo, and exact aspect-ratio
arithmetic.
