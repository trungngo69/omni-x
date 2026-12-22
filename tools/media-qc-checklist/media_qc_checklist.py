#!/usr/bin/env python3
"""Gate a campaign image or video before it ships, on evidence only.

Two failure modes this guards against, both seen in real delivery:

1. A revised file reuses the live filename. The chat app, CDN or
   platform cache keeps serving the old bytes under that name, so
   the reviewer approves a version nobody will ever see, or the
   audience sees a version nobody approved. Every revision gets a
   new versioned name: ``<slug>-<YYYY-MM-DD>-v<N>.<ext>``.

2. A checklist item is treated as passed because nobody marked it
   failed. "Logo looks fine" from memory, rendered text nobody read
   letter by letter, an aspect ratio assumed from the brief. Here
   an item with no evidence is UNKNOWN, and UNKNOWN blocks READY
   exactly like FAIL. Only recorded evidence passes.

The checker never looks at pixels. It checks the filename rules
mechanically and forces the human (or vision model) checks to be
recorded explicitly: the rendered text transcribed as read, the
logo confirmed as the real asset rather than a redraw, the frame
viewed at small size. Transcription is compared exactly, because
"close enough" is how a wrong word ships.

No network calls. Standard library only.
"""

import argparse
import json
import re
import sys
import unicodedata
from dataclasses import dataclass, field
from datetime import date

PASS = "PASS"
FAIL = "FAIL"
UNKNOWN = "UNKNOWN"

READY = "READY"
NOT_READY = "NOT_READY"

ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp", "mp4", "mov"}

_FILENAME_RE = re.compile(
    r"^(?P<slug>[a-z0-9]+(?:-[a-z0-9]+)*)"
    r"-(?P<date>\d{4}-\d{2}-\d{2})"
    r"-v(?P<version>[1-9]\d*)"
    r"\.(?P<ext>[a-z0-9]+)$"
)

# Words that mean the asset is not finished, wherever they appear in
# rendered text. Case-insensitive, whole word.
_PLACEHOLDER_RE = re.compile(
    r"\b(lorem|ipsum|placeholder|todo|tbd|xxx|sample text|your text here)\b",
    re.IGNORECASE,
)


def slugify(text):
    """Lowercase ASCII slug: accents folded, runs of junk become '-'.

    Raises ValueError when nothing slug-able remains, rather than
    inventing a name.
    """
    folded = unicodedata.normalize("NFKD", text)
    ascii_only = folded.encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_only.lower()).strip("-")
    if not slug:
        raise ValueError(f"cannot build a slug from {text!r}")
    return slug


def versioned_filename(slug_text, on_date, version, extension):
    """Build ``<slug>-<YYYY-MM-DD>-v<N>.<ext>`` with every part checked.

    ``on_date`` may be a ``datetime.date`` or an ISO ``YYYY-MM-DD``
    string; impossible dates (2026-02-30) are refused, not rolled
    over. ``version`` starts at 1 and only ever increases for a
    given slug and date. The extension must be a delivery format;
    anything else is refused so a working file cannot ship by
    accident under a delivery name.
    """
    if isinstance(on_date, str):
        try:
            on_date = date.fromisoformat(on_date)
        except ValueError:
            raise ValueError(f"not a real calendar date: {on_date!r}") from None
    if not isinstance(version, int) or isinstance(version, bool) or version < 1:
        raise ValueError(f"version must be an integer >= 1, got {version!r}")
    ext = extension.lower().lstrip(".")
    if ext not in ALLOWED_EXTENSIONS:
        raise ValueError(
            f"extension {extension!r} is not a delivery format "
            f"({', '.join(sorted(ALLOWED_EXTENSIONS))})"
        )
    return f"{slugify(slug_text)}-{on_date.isoformat()}-v{version}.{ext}"


@dataclass
class FilenameVerdict:
    name: str
    status: str  # PASS or FAIL
    problems: list = field(default_factory=list)
    parsed: dict = field(default_factory=dict)


def check_filename(name, existing_names=()):
    """Check one filename against the versioning rules.

    ``existing_names`` is every name already used for earlier
    revisions (sent, uploaded or live). Reusing one is a failure
    even if the name is perfectly formed: caches key on the name,
    so new bytes under an old name may never be seen.
    """
    problems = []
    parsed = {}
    base = name.rsplit("/", 1)[-1]
    if base != name:
        problems.append("pass a bare filename, not a path")
    match = _FILENAME_RE.match(base)
    if not match:
        problems.append(
            "name must be <slug>-<YYYY-MM-DD>-v<N>.<ext> with a "
            "lowercase hyphenated slug and version >= 1"
        )
    else:
        parsed = match.groupdict()
        parsed["version"] = int(parsed["version"])
        try:
            date.fromisoformat(parsed["date"])
        except ValueError:
            problems.append(f"{parsed['date']} is not a real calendar date")
        if parsed["ext"] not in ALLOWED_EXTENSIONS:
            problems.append(
                f"extension .{parsed['ext']} is not a delivery format "
                f"({', '.join(sorted(ALLOWED_EXTENSIONS))})"
            )
    if base in set(existing_names):
        problems.append(
            "name was already used for an earlier revision; "
            "bump the version instead of overwriting"
        )
    return FilenameVerdict(
        name=name,
        status=FAIL if problems else PASS,
        problems=problems,
        parsed=parsed,
    )


@dataclass
class CheckItem:
    name: str
    status: str  # PASS, FAIL or UNKNOWN
    detail: str


def _normalise_text(text):
    return " ".join(text.split())


def evaluate(spec):
    """Evaluate a QC spec dict; return (verdict, [CheckItem, ...]).

    Spec fields (all optional in shape, but missing evidence is
    UNKNOWN and blocks READY):

    filename          the delivery filename being shipped
    existing_names    names already used by earlier revisions
    expected_text     list of strings that must appear, exactly,
                      in the rendered asset
    rendered_text     transcription of the text as actually read
                      off the rendered asset, letter by letter
    logo_required     True when the brief requires a project logo
    logo_is_real_asset  True only when the placed logo is the real
                      supplied file, not an AI redraw or lookalike
    expected_aspect   e.g. "16:9"
    actual_size       [width, height] in pixels, as measured
    viewed_small      True when the asset was inspected at the
                      small size the audience will see
    """
    items = []

    filename = spec.get("filename")
    if not filename:
        items.append(CheckItem("filename", UNKNOWN, "no filename recorded"))
    else:
        verdict = check_filename(filename, spec.get("existing_names", ()))
        items.append(
            CheckItem(
                "filename",
                verdict.status,
                "; ".join(verdict.problems) or f"{filename} is a fresh versioned name",
            )
        )

    expected = spec.get("expected_text")
    rendered = spec.get("rendered_text")
    if expected is None or rendered is None:
        items.append(
            CheckItem(
                "rendered-text",
                UNKNOWN,
                "expected_text and a letter-by-letter rendered_text "
                "transcription are both required",
            )
        )
    else:
        haystack = _normalise_text(rendered)
        missing = [t for t in expected if _normalise_text(t) not in haystack]
        if missing:
            items.append(
                CheckItem(
                    "rendered-text",
                    FAIL,
                    "not found exactly as rendered: " + "; ".join(repr(m) for m in missing),
                )
            )
        else:
            items.append(
                CheckItem(
                    "rendered-text",
                    PASS,
                    f"all {len(expected)} expected string(s) read back exactly",
                )
            )
        placeholder = _PLACEHOLDER_RE.search(rendered)
        items.append(
            CheckItem(
                "no-placeholder",
                FAIL if placeholder else PASS,
                f"placeholder wording rendered: {placeholder.group(0)!r}"
                if placeholder
                else "no placeholder wording in rendered text",
            )
        )
        if "—" in rendered or "–" in rendered:
            items.append(
                CheckItem(
                    "no-em-dash",
                    FAIL,
                    "rendered text contains an em/en dash; rewrite with a plain hyphen or comma",
                )
            )
        else:
            items.append(CheckItem("no-em-dash", PASS, "no em/en dash in rendered text"))

    if spec.get("logo_required"):
        real = spec.get("logo_is_real_asset")
        if real is None:
            items.append(
                CheckItem(
                    "logo",
                    UNKNOWN,
                    "logo required but nobody recorded whether the placed "
                    "logo is the real supplied asset",
                )
            )
        elif real:
            items.append(CheckItem("logo", PASS, "real supplied logo asset placed"))
        else:
            items.append(
                CheckItem(
                    "logo",
                    FAIL,
                    "logo is a redraw/lookalike, not the real supplied asset",
                )
            )
    elif "logo_required" not in spec:
        items.append(
            CheckItem("logo", UNKNOWN, "brief does not state whether a logo is required")
        )
    else:
        items.append(CheckItem("logo", PASS, "no logo required by the brief"))

    expected_aspect = spec.get("expected_aspect")
    actual_size = spec.get("actual_size")
    if not expected_aspect or not actual_size:
        items.append(
            CheckItem(
                "aspect-ratio",
                UNKNOWN,
                "expected_aspect and measured actual_size are both required",
            )
        )
    else:
        try:
            want_w, want_h = (int(part) for part in expected_aspect.split(":"))
            got_w, got_h = (int(actual_size[0]), int(actual_size[1]))
            # Cross-multiply instead of dividing: exact, no float drift.
            ok = got_w * want_h == got_h * want_w
        except (ValueError, TypeError, IndexError):
            items.append(
                CheckItem("aspect-ratio", FAIL, f"unparsable aspect/size: {expected_aspect!r} {actual_size!r}")
            )
        else:
            items.append(
                CheckItem(
                    "aspect-ratio",
                    PASS if ok else FAIL,
                    f"measured {got_w}x{got_h} against expected {expected_aspect}",
                )
            )

    viewed = spec.get("viewed_small")
    if viewed is None:
        items.append(
            CheckItem(
                "viewed-small",
                UNKNOWN,
                "nobody recorded viewing the asset at audience size",
            )
        )
    elif viewed:
        items.append(CheckItem("viewed-small", PASS, "inspected at small size"))
    else:
        items.append(CheckItem("viewed-small", FAIL, "not yet viewed at small size"))

    verdict = READY if all(item.status == PASS for item in items) else NOT_READY
    return verdict, items


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Versioned media filenames plus an evidence-based QC gate."
    )
    parser.add_argument("--name", metavar="SLUG", help="build a versioned filename")
    parser.add_argument("--date", help="ISO date for --name (default: today)")
    parser.add_argument("--version", type=int, default=1)
    parser.add_argument("--ext", default="png")
    parser.add_argument("--check-filename", metavar="NAME")
    parser.add_argument(
        "--existing",
        action="append",
        default=[],
        metavar="NAME",
        help="a filename already used by an earlier revision (repeatable)",
    )
    parser.add_argument("--spec", metavar="FILE", help="JSON QC spec to evaluate")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    if args.name:
        try:
            name = versioned_filename(
                args.name, args.date or date.today(), args.version, args.ext
            )
        except ValueError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1
        print(name)
        return 0

    if args.check_filename:
        verdict = check_filename(args.check_filename, args.existing)
        if args.json:
            print(json.dumps(verdict.__dict__, indent=2))
        else:
            print(f"{verdict.status}: {verdict.name}")
            for problem in verdict.problems:
                print(f"  - {problem}")
        return 0 if verdict.status == PASS else 1

    if args.spec:
        with open(args.spec, encoding="utf-8") as handle:
            spec = json.load(handle)
        verdict, items = evaluate(spec)
        if args.json:
            print(
                json.dumps(
                    {
                        "verdict": verdict,
                        "items": [item.__dict__ for item in items],
                    },
                    indent=2,
                )
            )
        else:
            for item in items:
                print(f"{item.status:7} {item.name}: {item.detail}")
            print(f"VERDICT: {verdict}")
        return 0 if verdict == READY else 1

    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
