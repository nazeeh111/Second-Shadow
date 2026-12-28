"""Check the connection between earlier shutter logs and later 111934 reports.

Read only local files. The aggregate is private. No result earns negative credit.
"""

import csv
import json
import re
from collections import Counter
from datetime import datetime
from hashlib import sha256
from io import BytesIO, StringIO
from pathlib import Path

from field import frames

from . import returns as east


def need(ok):
    if not ok:
        raise ValueError("inspect original local inputs")


def rows(blob):
    return csv.reader(StringIO(blob.decode("utf-8-sig"), newline=""), strict=True)


def commitments(blob):
    src = rows(blob)
    need(next(src, None) == ["camera", "log_commitment"])
    expected = {}
    normalized = set()
    for record in src:
        need(len(record) == 2)
        label, seal = record
        need(re.fullmatch("[A-Za-z0-9][A-Za-z0-9_-]{0,47}", label))
        need(label.casefold() not in normalized)
        need(seal == "ABSENT" or re.fullmatch("[a-f0-9]{64}", seal))
        normalized.add(label.casefold())
        expected[label] = seal
    need(expected)
    return expected


def phase(item, times):
    """Classify a whole exposure for every allowed clock and shutter error."""
    start, end, d0, d1, r0, r1, common = times
    # All arguments are us. Double them here to preserve half-us boundaries.
    low = 2 * (item.mid - item.residual) - item.hi
    high = 2 * (item.mid + item.residual) + item.hi
    if low < 2 * (start + common) or high > 2 * (end - common):
        return "outside"
    # Both contacts and the exposure undergo exactly the same clock shift.
    if high <= 2 * d0:
        return "before"
    if low >= 2 * d1 and high <= 2 * r0:
        return "between"
    if low >= 2 * r1:
        return "after"
    return "boundary"


def support(items, times):
    """A sufficient bracket on a continuous run. Never splice across a loss."""
    common = times[-1]
    previous = None
    prior = None
    stages = 0
    found = False
    for item in items:
        if item is not None:
            if prior is not None and (item.seq <= prior.seq or item.mid <= prior.mid):
                return "ambiguous_order"
            if common < item.shared:
                return "understated_clock"
            if prior is not None and prior.shared != item.shared:
                return "changed_clock"
            prior = item
        if (
            item is None
            or item.error > 5000
            or not 20000 <= item.lo <= item.hi <= 25000
        ):
            previous = None
            stages = 0
            continue
        if previous is not None and frames.pair(previous, item)[1]:
            stages = 0
        previous = item
        region = phase(item, times)
        if region == "before":
            stages = 1
        elif region == "between" and stages == 1:
            stages = 2
        elif region == "after" and stages == 2:
            found = True
        elif region == "outside":
            stages = 0
    return "bracketed" if found else "no_complete_run"


def log_problem(raw, common):
    """Loss removes flux information, not populated clock or counter evidence."""
    reader = rows(raw)
    need(next(reader) == frames.COLUMNS)
    sequence = stamp = shared = None
    for row in reader:
        # read_series has already validated each populated field. A flagged
        # row may lack some metadata. Keep tracking the other columns.
        if row[1]:
            number = int(row[1])
            if sequence is not None and number <= sequence:
                return "ambiguous_order"
            sequence = number
        if row[2]:
            time = datetime.fromisoformat(row[2])
            if stamp is not None and time <= stamp:
                return "ambiguous_order"
            stamp = time
        if row[5]:
            error = int(row[5])
            if common is not None and error > common:
                return "understated_clock"
            if shared is not None and error != shared:
                return "changed_clock"
            shared = error
    return None


def frame_sequence(raw):
    # The event reader already validated the exact same bytes in memory.
    reader = rows(raw)
    need(next(reader) == frames.COLUMNS)
    for row in reader:
        yield frames.parse(row[1:-1], east.clock.REF) if row[-1] == "ok" else None


def original_clock(raw, seal, public):
    manual = sha256(east.TAG + sha256(public).digest() + raw).hexdigest()
    if manual != seal:
        return None
    result = east.shutter.read_series(
        BytesIO(raw), 111934, east.ZERO, east.STOP, east.TAG, public
    )
    need(result["log_commitment"] == manual and result["event"] == 111934)
    return result


def inspect(roster, contact_bytes, read_clock, filenames):
    """Inputs are bytes except for a local per-camera log reader and its inventory."""
    # Establish every flag before considering timing, including unlisted reports.
    stream = StringIO(contact_bytes.decode("utf-8-sig"), newline="")
    report = east.contacts(stream, True)
    scored = {v["camera"]: v for v in report["private_do_not_publish"]}
    reader = rows(contact_bytes)
    need(next(reader) == east.c.COLS)
    by_camera = {row[0]: row for row in reader}
    need(len(by_camera) == report["reports"])
    expected = commitments(roster)
    paths = {"clock-" + label + ".csv" for label in expected}
    public = east.window()
    coverage = Counter()
    controls = Counter()
    repeated = Counter(v for v in expected.values() if v != "ABSENT")
    repeats = sum(n for n in repeated.values() if n > 1)
    extra = len(set(filenames) - paths)
    no_report = len(set(expected) - by_camera.keys())
    no_registration = len(by_camera.keys() - set(expected))
    review = bool(
        report["review_required"] or repeats or extra or no_report or no_registration
    )
    for label, seal in expected.items():
        row = by_camera.get(label)
        name = "clock-" + label + ".csv"
        if seal == "ABSENT":
            coverage["declared_absent"] += 1
            if name in filenames or (
                row and (row[1] not in ("loss", "missing") or row[2] != "unassessed")
            ):
                coverage["absence_conflict"] += 1
                review = True
            continue
        if name not in filenames:
            coverage["file_missing"] += 1
            review = True
            continue
        try:
            raw = read_clock(name)
            timing = original_clock(raw, seal, public)
            if timing is None:
                coverage["changed"] += 1
                review = True
                continue
        except (OSError, ValueError, UnicodeError, csv.Error, ArithmeticError):
            coverage["unreadable"] += 1
            review = True
            continue
        complete = timing["passes_timing_only"]
        coverage["full_timing" if complete else "failed_timing"] += 1
        bound = int(row[14]) if row and row[1] == "two_edges" else None
        problem = log_problem(raw, bound)
        if problem:
            coverage["clock_conflict"] += 1
            review = True
        if row is None:
            continue
        if not complete and row[2] == "no_candidate":
            review = True
        if row[1] != "two_edges":
            continue
        score = scored.get(label)
        if score is None:
            controls["unscored_pair"] += 1
            review = True
            continue
        times = (*map(east.stamp, row[8:14]), int(row[14]))
        state = problem or support(frame_sequence(raw), times)
        if state == "bracketed":
            controls[
                "full_timing"
                if complete and score["both_inside_recording"]
                else "local_only"
            ] += 1
        else:
            controls[state] += 1
            review = True
    return {
        "event": 111934,
        "enrolled": len(expected),
        "primary_reports": report["primary"],
        "reports": report["reports"],
        "missing_reports": no_report,
        "unregistered_reports": no_registration,
        "unregistered_logs": extra,
        "cameras_sharing_timing_bytes": repeats,
        "timing": dict(coverage),
        "primary_scores_from_contacts_only": report["two_contact_status"]["scored"],
        "timing_checks_on_matched_contact_pairs": dict(controls),
        "secondary_flags": report["secondary_flags"],
        "review_required": review,
        "action": "REFER FOR INDEPENDENT REDUCTION" if review else "ABSTAIN",
        "field": "ABSTAIN",
        "field_validation": "PENDING",
        "field_credit": False,
        "exclusions": [],
    }


def load(folder):
    need(folder.is_dir() and not folder.is_symlink())

    def local(name):
        p = folder / name
        need(p.is_file() and not p.is_symlink())
        return p.read_bytes()

    files = {p.name for p in folder.iterdir() if p.name.lower().startswith("clock-")}
    return inspect(local("roster.csv"), local("contacts.csv"), local, files)


def main():
    ap = east.Local(
        prog="python3 -B -m cadence.east.reconcile",
        description=__doc__,
        allow_abbrev=False,
    )
    ap.add_argument("folder", type=Path)
    args = ap.parse_args()
    try:
        result = load(args.folder)
    except (OSError, ValueError, UnicodeError, csv.Error, ArithmeticError):
        print(
            json.dumps(
                {
                    "event": 111934,
                    "action": "REVIEW ALL ORIGINALS AND REFER ANY CANDIDATE",
                    "field": "ABSTAIN",
                    "review_required": True,
                    "field_credit": False,
                    "exclusions": [],
                }
            )
        )
        return 2
    print(json.dumps(result, indent=2, sort_keys=True))
    return 2 if result["review_required"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
