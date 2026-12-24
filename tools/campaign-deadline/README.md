# campaign-deadline

Convert a stated campaign deadline to Asia/Bangkok, or refuse.
A deadline without a timezone is not a deadline, it is a guess
with a date attached.

Added 2026-12-23. Briefs state deadlines as "Dec 27, 23:59",
"11:59 PM PST", "2026-12-27T16:59:00Z" and a dozen other shapes.
The expensive failures are silent ones:

- assuming UTC for a time the organiser meant locally, or the
  reader's zone for the organiser's;
- reading an ambiguous abbreviation as whichever zone came to
  mind first: CST is Central (UTC-6), China (UTC+8) and Cuba
  (UTC-5), a 14-hour spread on one three-letter token;
- treating a bare date as a deadline, when "Dec 27" is 24
  different instants;
- trusting a stated weekday that disagrees with the date, when
  one of the two is a typo;
- converting a local time that never occurs (spring-forward gap)
  or occurs twice (fall-back fold) as if it were ordinary.

This tool converts only when the timezone is stated in the text
or supplied explicitly with `--tz`. Everything else is a refusal
with a named reason, exit code 2, and the fix is always the same:
go back to the source and get the zone.

## Usage

```bash
python3 campaign_deadline.py "Dec 27, 2026 11:59 PM PST" \
    --buffer-hours 6
```

```text
stated:    Dec 27, 2026 11:59 PM PST (America/Los_Angeles)
UTC:       2026-12-28T07:59:00+00:00
Bangkok:   Mon 2026-12-28 14:59 +07 (2026-12-28T14:59:00+07:00)
status:    OPEN (403220s remaining)
safe by:   2026-12-28T08:59:00+07:00 (6.0h buffer)
```

Note the date change: a Dec 27 deadline on the US west coast is
already Dec 28 in Bangkok. That one-day slip is the whole point
of converting explicitly instead of eyeballing.

Refusals:

```bash
python3 campaign_deadline.py "Dec 27, 2026 23:59"
# REFUSED MISSING_TIMEZONE: no timezone stated and none supplied
# with --tz; refusing to assume UTC or the reader's zone

python3 campaign_deadline.py "Dec 27, 2026 11:59 PM CST"
# REFUSED AMBIGUOUS_ABBREVIATION: CST can mean Central (UTC-6),
# China (UTC+8) or Cuba (UTC-5); get the IANA name or UTC offset
# from the source
```

Accepted shapes: ISO 8601 with `Z`, an offset, or a zone name;
`Mon DD, YYYY HH:MM ZONE` and `DD Month YYYY HH:MM ZONE` text
with optional weekday, ordinal suffix, `at`, and AM/PM. Zones may
be IANA names (`America/New_York`) or unambiguous abbreviations
from a fixed table (`PST`, `GST`, `JST`, ...). `--now` pins the
instant remaining time is measured against, `--json` gives a
machine-readable verdict, `--fold 0|1` picks a side of a
fall-back fold.

## Refusal codes

- `MISSING_TIMEZONE`: no zone in the text, none supplied.
- `AMBIGUOUS_ABBREVIATION`: CST, IST, AST and friends.
- `UNKNOWN_TIMEZONE`: not an IANA name or table abbreviation.
- `MISSING_TIME`: a date with no time of day.
- `WEEKDAY_MISMATCH`: stated weekday disagrees with the date.
- `ZONE_CONFLICT`: text and `--tz` name different zones.
- `NONEXISTENT_LOCAL_TIME`: the wall time is skipped by a
  spring-forward jump in its zone.
- `AMBIGUOUS_LOCAL_TIME`: the wall time occurs twice in a
  fall-back fold and no `--fold` was given.
- `UNPARSEABLE`: anything else, including impossible dates.

## Limits

- Abbreviation mapping is a fixed table, deliberately small.
  A brief using an abbreviation outside it gets refused, not
  resolved from memory; supply the IANA name with `--tz` once
  the source confirms it. Note that a table entry pins the zone,
  not the offset: `PST` in July still converts through
  America/Los_Angeles rules for July, because briefs that write
  PST in summer almost always mean Pacific Time, and the offset
  that matters is the one in force on the deadline date.
- English month and weekday names only.
- The tool converts what was stated. It cannot tell whether the
  brief itself stated the organiser's real deadline, whether
  "23:59" meant inclusive, or whether a grace period exists.
  The `--buffer-hours` safe-submit-by time is the defence there.
- Standard library only, using the system IANA database through
  `zoneinfo`. No network calls.

## Source

Timezone rules come from the IANA Time Zone Database,
https://www.iana.org/time-zones, accessed through Python's
`zoneinfo` module, https://docs.python.org/3/library/zoneinfo.html,
both checked 2026-12-23. No code or text was copied from any
source; the parser, abbreviation tables and refusal rules are
OMNI X's own, written from deadline-conversion lessons.

## Tests

```bash
python3 -m unittest test_campaign_deadline -v
```

30 tests: ISO Zulu/offset forms, US Pacific and Eastern across
daylight saving, IANA names in text, Dubai and Kathmandu
offsets, midnight and ordinal forms, `--tz` supplied and
agreeing, and refusals for missing or ambiguous zones, bare
dates, weekday mismatch, zone conflict, spring-forward gaps,
fall-back folds with and without `--fold`, impossible dates and
out-of-range offsets, plus open/closed reporting with a buffer.
