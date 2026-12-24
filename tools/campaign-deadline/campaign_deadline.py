#!/usr/bin/env python3
"""Convert a stated campaign deadline to Asia/Bangkok, or refuse.

A deadline without a timezone is not a deadline, it is a guess with
a date attached. Campaign briefs state deadlines as "Dec 27, 23:59",
"11:59 PM PST", "2026-12-27T16:59:00Z" and a dozen other shapes,
and the expensive failures are silent ones: assuming UTC for a
local time, assuming the reader's zone for the organiser's, or
reading an ambiguous abbreviation (CST is Central, China and Cuba)
as whichever one came to mind first.

This tool accepts a deadline only when the timezone is stated in
the text or supplied explicitly with --tz, converts it to
Asia/Bangkok (and UTC), and refuses, with a named reason, when:

- no timezone is stated and none is supplied (MISSING_TIMEZONE);
- the abbreviation is ambiguous (AMBIGUOUS_ABBREVIATION);
- only a date is given, with no time of day (MISSING_TIME), because
  "Dec 27" is 24 different deadlines;
- a stated weekday disagrees with the date (WEEKDAY_MISMATCH);
- the local time never occurs (spring-forward gap) or occurs
  twice (fall-back fold) in its zone (NONEXISTENT_LOCAL_TIME /
  AMBIGUOUS_LOCAL_TIME), unless --fold picks the fold side;
- the text does not parse at all (UNPARSEABLE).

It never guesses. A refusal is the correct output for a brief that
does not say enough; go back to the source and get the zone.

Standard library only (zoneinfo + the system IANA database).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

TARGET_ZONE = "Asia/Bangkok"

# Abbreviations with exactly one common meaning in campaign briefs.
# Anything not listed here and not an IANA name is refused rather
# than resolved from memory.
UNAMBIGUOUS_ABBREVIATIONS = {
    "UTC": "UTC",
    "GMT": "UTC",
    "PST": "America/Los_Angeles",
    "PDT": "America/Los_Angeles",
    "EST": "America/New_York",
    "EDT": "America/New_York",
    "MST": "America/Denver",
    "MDT": "America/Denver",
    "AKST": "America/Anchorage",
    "AKDT": "America/Anchorage",
    "HST": "Pacific/Honolulu",
    "BST": "Europe/London",
    "CET": "Europe/Paris",
    "CEST": "Europe/Paris",
    "EET": "Europe/Bucharest",
    "EEST": "Europe/Bucharest",
    "MSK": "Europe/Moscow",
    "GST": "Asia/Dubai",
    "PKT": "Asia/Karachi",
    "NPT": "Asia/Kathmandu",
    "ICT": "Asia/Bangkok",
    "WIB": "Asia/Jakarta",
    "WITA": "Asia/Makassar",
    "WIT": "Asia/Jayapura",
    "SGT": "Asia/Singapore",
    "HKT": "Asia/Hong_Kong",
    "PHT": "Asia/Manila",
    "JST": "Asia/Tokyo",
    "KST": "Asia/Seoul",
    "AEST": "Australia/Sydney",
    "AEDT": "Australia/Sydney",
    "ACST": "Australia/Adelaide",
    "ACDT": "Australia/Adelaide",
    "AWST": "Australia/Perth",
    "NZST": "Pacific/Auckland",
    "NZDT": "Pacific/Auckland",
    "BRT": "America/Sao_Paulo",
    "ART": "America/Argentina/Buenos_Aires",
    "CLT": "America/Santiago",
    "SAST": "Africa/Johannesburg",
    "EAT": "Africa/Nairobi",
    "WAT": "Africa/Lagos",
}

# Abbreviations that name several zones. Resolving one of these
# from context is exactly the silent error this tool exists to stop.
AMBIGUOUS_ABBREVIATIONS = {
    "CST": "Central (UTC-6), China (UTC+8) or Cuba (UTC-5)",
    "CDT": "Central Daylight (UTC-5) or Cuba Daylight (UTC-4)",
    "IST": "India (UTC+5:30), Ireland (UTC+1) or Israel (UTC+2)",
    "AST": "Atlantic (UTC-4), Arabia (UTC+3) or Alaska (old)",
    "ADT": "Atlantic Daylight (UTC-3) or Arabia Daylight",
    "SST": "Samoa (UTC-11) or Singapore (old, UTC+8)",
    "CAT": "Central Africa (UTC+2) or Central America (old)",
    "CST8CDT": "a POSIX rule name, not a stated zone",
}

MONTHS = {
    "jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3,
    "march": 3, "apr": 4, "april": 4, "may": 5, "jun": 6,
    "june": 6, "jul": 7, "july": 7, "aug": 8, "august": 8,
    "sep": 9, "sept": 9, "september": 9, "oct": 10, "october": 10,
    "nov": 11, "november": 11, "dec": 12, "december": 12,
}

WEEKDAYS = {
    "mon": 0, "monday": 0, "tue": 1, "tues": 1, "tuesday": 1,
    "wed": 2, "wednesday": 2, "thu": 3, "thur": 3, "thurs": 3,
    "thursday": 3, "fri": 4, "friday": 4, "sat": 5, "saturday": 5,
    "sun": 6, "sunday": 6,
}


class Refusal(Exception):
    """A deadline that must not be converted, with a named reason."""

    def __init__(self, code: str, detail: str):
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.detail = detail


@dataclass
class Deadline:
    stated: str
    zone_name: str
    aware: datetime  # in its stated zone
    fold: int | None = None

    @property
    def utc(self) -> datetime:
        return self.aware.astimezone(timezone.utc)

    @property
    def bangkok(self) -> datetime:
        return self.aware.astimezone(ZoneInfo(TARGET_ZONE))


def resolve_zone(token: str) -> str:
    """Map a stated zone token to an IANA name, or refuse."""
    token = token.strip().strip("()[],")
    upper = token.upper()
    if upper in AMBIGUOUS_ABBREVIATIONS:
        raise Refusal(
            "AMBIGUOUS_ABBREVIATION",
            f"{upper} can mean {AMBIGUOUS_ABBREVIATIONS[upper]}; "
            "get the IANA name or UTC offset from the source",
        )
    if upper in UNAMBIGUOUS_ABBREVIATIONS:
        return UNAMBIGUOUS_ABBREVIATIONS[upper]
    try:
        ZoneInfo(token)
    except (ZoneInfoNotFoundError, ValueError):
        raise Refusal(
            "UNKNOWN_TIMEZONE",
            f"{token!r} is not a known IANA name or unambiguous "
            "abbreviation; refusing to guess",
        )
    return token


def _check_weekday(naive: datetime, weekday_word: str | None) -> None:
    if weekday_word is None:
        return
    stated = WEEKDAYS[weekday_word.lower().rstrip(".")]
    if naive.weekday() != stated:
        raise Refusal(
            "WEEKDAY_MISMATCH",
            f"brief says {weekday_word} but {naive.date()} is a "
            f"{naive.strftime('%A')}; one of the two is wrong, "
            "check the source before trusting either",
        )


def _attach_zone(naive: datetime, zone_name: str,
                 fold: int | None) -> datetime:
    """Attach a zone, refusing gap and fold local times.

    A wall time in a spring-forward gap never happens; one in a
    fall-back fold happens twice, an hour apart. zoneinfo will
    happily assign an offset to both, so detect them by round-trip:
    converting to UTC and back must reproduce the same wall time
    and offset, and the two fold values must agree unless the
    caller picked a side.
    """
    zone = ZoneInfo(zone_name)
    candidates = []
    for f in (0, 1):
        aware = naive.replace(tzinfo=zone, fold=f)
        back = aware.astimezone(timezone.utc).astimezone(zone)
        if back.replace(tzinfo=None) == naive and \
                back.utcoffset() == aware.utcoffset():
            candidates.append(aware)
    if not candidates:
        raise Refusal(
            "NONEXISTENT_LOCAL_TIME",
            f"{naive} never occurs in {zone_name} (clock jumps over "
            "it); the brief's time or zone is wrong",
        )
    offsets = {c.utcoffset() for c in candidates}
    if len(offsets) > 1:
        if fold is None:
            raise Refusal(
                "AMBIGUOUS_LOCAL_TIME",
                f"{naive} occurs twice in {zone_name} (fall-back "
                "fold); pass --fold 0 for the first occurrence or "
                "--fold 1 for the second",
            )
        return naive.replace(tzinfo=zone, fold=fold)
    return candidates[0]


_OFFSET_RE = re.compile(
    r"(?P<sign>[+-])(?P<h>\d{1,2})(?::?(?P<m>\d{2}))?$")
_ISO_RE = re.compile(
    r"^(?P<date>\d{4}-\d{2}-\d{2})[T ]"
    r"(?P<time>\d{1,2}:\d{2}(?::\d{2})?)"
    r"\s*(?P<zone>Z|[+-]\d{1,2}(?::?\d{2})?|[A-Za-z][A-Za-z0-9_+\-/]*)?$")
_TEXT_RE = re.compile(
    r"^(?:(?P<weekday>[A-Za-z]+)\.?,?\s+)?"
    r"(?:(?P<month1>[A-Za-z]+)\.?\s+(?P<day1>\d{1,2})(?:st|nd|rd|th)?,?\s+"
    r"(?P<year1>\d{4})"
    r"|(?P<day2>\d{1,2})(?:st|nd|rd|th)?\s+(?P<month2>[A-Za-z]+)\.?,?\s+"
    r"(?P<year2>\d{4})"
    r"|(?P<year3>\d{4})-(?P<month3>\d{1,2})-(?P<day3>\d{1,2}))"
    r"(?:\s+(?:at\s+)?(?P<time>\d{1,2}(?::\d{2})?(?::\d{2})?"
    r"\s*(?:[AaPp]\.?[Mm]\.?)?))?"
    r"(?:\s+(?P<zone>[A-Za-z][A-Za-z0-9_+\-/]*|[+-]\d{1,2}(?::?\d{2})?))?$")


def _parse_time(text: str) -> tuple[int, int, int]:
    text = text.strip().lower().replace(".", "")
    ampm = None
    if text.endswith("am") or text.endswith("pm"):
        ampm = text[-2:]
        text = text[:-2].strip()
    parts = text.split(":")
    hour = int(parts[0])
    minute = int(parts[1]) if len(parts) > 1 else 0
    second = int(parts[2]) if len(parts) > 2 else 0
    if ampm:
        if not 1 <= hour <= 12:
            raise Refusal("UNPARSEABLE",
                          f"hour {hour} cannot pair with {ampm}")
        if ampm == "pm" and hour != 12:
            hour += 12
        if ampm == "am" and hour == 12:
            hour = 0
    if not (0 <= hour <= 23 and 0 <= minute <= 59 and 0 <= second <= 59):
        raise Refusal("UNPARSEABLE", f"time {text!r} is out of range")
    return hour, minute, second


def parse_deadline(text: str, tz: str | None = None,
                   fold: int | None = None) -> Deadline:
    """Parse a stated deadline. Raises Refusal instead of guessing."""
    stated = text.strip()
    if not stated:
        raise Refusal("UNPARSEABLE", "empty deadline text")

    iso = _ISO_RE.match(stated)
    if iso:
        date_part = iso.group("date")
        hour, minute, second = _parse_time(iso.group("time"))
        year, month, day = (int(p) for p in date_part.split("-"))
        zone_token = iso.group("zone")
        weekday_word = None
    else:
        m = _TEXT_RE.match(stated)
        if not m:
            raise Refusal(
                "UNPARSEABLE",
                f"cannot parse {stated!r}; supported shapes are ISO "
                "8601 and 'Mon DD, YYYY HH:MM ZONE' style text",
            )
        weekday_word = m.group("weekday")
        if weekday_word and weekday_word.lower().rstrip(".") not in WEEKDAYS:
            raise Refusal("UNPARSEABLE",
                          f"{weekday_word!r} is not a weekday name")
        if m.group("month1"):
            month_word, day, year = (m.group("month1"),
                                     int(m.group("day1")),
                                     int(m.group("year1")))
            month = MONTHS.get(month_word.lower().rstrip("."))
        elif m.group("month2"):
            month_word, day, year = (m.group("month2"),
                                     int(m.group("day2")),
                                     int(m.group("year2")))
            month = MONTHS.get(month_word.lower().rstrip("."))
        else:
            year, month, day = (int(m.group("year3")),
                                int(m.group("month3")),
                                int(m.group("day3")))
            month_word = None
        if month is None:
            raise Refusal("UNPARSEABLE",
                          f"{month_word!r} is not a month name")
        if m.group("time") is None:
            raise Refusal(
                "MISSING_TIME",
                "only a date is stated; a bare date is 24 different "
                "deadlines, get the time of day from the source",
            )
        hour, minute, second = _parse_time(m.group("time"))
        zone_token = m.group("zone")

    try:
        naive = datetime(year, month, day, hour, minute, second)
    except ValueError as exc:
        raise Refusal("UNPARSEABLE", f"impossible date/time: {exc}")
    _check_weekday(naive, weekday_word)

    if zone_token is None:
        if tz is None:
            raise Refusal(
                "MISSING_TIMEZONE",
                "no timezone stated and none supplied with --tz; "
                "refusing to assume UTC or the reader's zone",
            )
        zone_token = tz
    elif tz is not None and zone_token.upper() not in ("Z",) \
            and not _OFFSET_RE.match(zone_token):
        # Both stated and supplied: they must agree, else one is a
        # transcription error waiting to cost a submission.
        if resolve_zone(zone_token) != resolve_zone(tz):
            raise Refusal(
                "ZONE_CONFLICT",
                f"text states {zone_token} but --tz says {tz}; "
                "resolve the disagreement before converting",
            )

    if zone_token.upper() == "Z":
        aware = naive.replace(tzinfo=timezone.utc)
        return Deadline(stated, "UTC", aware, fold)
    offset = _OFFSET_RE.match(zone_token)
    if offset:
        sign = 1 if offset.group("sign") == "+" else -1
        delta = sign * timedelta(hours=int(offset.group("h")),
                                 minutes=int(offset.group("m") or 0))
        if abs(delta) > timedelta(hours=14):
            raise Refusal("UNPARSEABLE",
                          f"UTC offset {zone_token} is out of range")
        aware = naive.replace(tzinfo=timezone(delta))
        return Deadline(stated, f"UTC{zone_token}", aware, fold)

    zone_name = resolve_zone(zone_token)
    aware = _attach_zone(naive, zone_name, fold)
    return Deadline(stated, zone_name, aware, fold)


def report(deadline: Deadline, now: datetime | None = None,
           buffer_hours: float = 0.0) -> dict:
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        raise Refusal("UNPARSEABLE", "--now must carry a timezone")
    remaining = deadline.utc - now.astimezone(timezone.utc)
    safe_by = deadline.bangkok - timedelta(hours=buffer_hours)
    return {
        "stated": deadline.stated,
        "zone": deadline.zone_name,
        "deadline_utc": deadline.utc.isoformat(),
        "deadline_bangkok": deadline.bangkok.isoformat(),
        "deadline_bangkok_human": deadline.bangkok.strftime(
            "%a %Y-%m-%d %H:%M %Z"),
        "status": "OPEN" if remaining.total_seconds() > 0 else "CLOSED",
        "remaining_seconds": int(remaining.total_seconds()),
        "safe_submit_by_bangkok": safe_by.isoformat(),
        "buffer_hours": buffer_hours,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Convert a stated campaign deadline to "
                    "Asia/Bangkok, refusing to guess a timezone.")
    parser.add_argument("deadline",
                        help="e.g. 'Dec 27, 2026 11:59 PM PST' or "
                             "'2026-12-27T16:59:00Z'")
    parser.add_argument("--tz", help="IANA name or unambiguous "
                        "abbreviation, when the text states none")
    parser.add_argument("--fold", type=int, choices=(0, 1),
                        help="pick a side of a fall-back fold")
    parser.add_argument("--now", help="ISO instant to measure "
                        "remaining time against (default: now)")
    parser.add_argument("--buffer-hours", type=float, default=0.0,
                        help="safety buffer subtracted for the "
                             "safe-submit-by time")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    try:
        deadline = parse_deadline(args.deadline, tz=args.tz,
                                  fold=args.fold)
        now = None
        if args.now:
            now = datetime.fromisoformat(
                args.now.replace("Z", "+00:00"))
        result = report(deadline, now=now,
                        buffer_hours=args.buffer_hours)
    except Refusal as refusal:
        if args.json:
            print(json.dumps({"verdict": "REFUSED",
                              "code": refusal.code,
                              "detail": refusal.detail}, indent=2))
        else:
            print(f"REFUSED {refusal.code}: {refusal.detail}")
        return 2

    if args.json:
        print(json.dumps({"verdict": "CONVERTED", **result},
                         indent=2))
    else:
        print(f"stated:    {result['stated']} ({result['zone']})")
        print(f"UTC:       {result['deadline_utc']}")
        print(f"Bangkok:   {result['deadline_bangkok_human']} "
              f"({result['deadline_bangkok']})")
        print(f"status:    {result['status']} "
              f"({result['remaining_seconds']}s remaining)")
        if args.buffer_hours:
            print(f"safe by:   {result['safe_submit_by_bangkok']} "
                  f"({args.buffer_hours}h buffer)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
