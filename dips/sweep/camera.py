"""Local optical diagnostic for one quiet 241 s rehearsal, never field evidence."""

import argparse
import csv
import io
import json
import math
import re
import sys
from bisect import bisect_right
from decimal import Decimal
from hashlib import sha256
from pathlib import Path

from . import intervals, veto
from .source import HERE

DISC = HERE.parent / "disc"
# These standalone readers predate the sweep package. Import the unchanged
# clock and sampling tests from their original directory, then restore lookup.
sys.path.insert(0, str(DISC))
try:
    import rehearse
finally:
    sys.path.pop(0)

FIELDS = rehearse.COLUMNS
GATES = {
    "field": "ABSTAIN",
    "field_credit": False,
    "injection_attestation": False,
    "response_calibrated": False,
    "measurement_authenticated": False,
}
PLAN = "43abf18e6fcbe4c6665c0f6c40c5ff24aec9ade9825fa97c719c3e77b68b3b4e"
SOURCES = {
    DISC
    / "rehearse.py": "49c1479aba352968d17123a7798d285c49db7994d30669ac5796331f83c9959c",
    DISC
    / "optics.py": "65e03178a2955f4f3788afdd6ec83d944b2999c326bf48f1b54ce95f9052b5c9",
    DISC
    / "recovery.py": "fc72fde8bcfaed1d7736d7119189f08fbec18cc3a2c473cd2d02042f56a66cbf",
    HERE
    / "veto.py": "c6003785ca6f7a9e2864f9172e1183cc2d9278a0fa9d3ca2028a5bbe3624648f",
    HERE.parent
    / "gaps"
    / "ports.py": "10437b32ce4a9bc066a7c15c6fc89fb7c3fd4552568f7242186574a01926ec7e",
    HERE / "camera-plan.md": PLAN,
}
DECIMAL = re.compile(r"[+]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?")
need = rehearse.need


def protocol():
    for name in ("optics", "recovery", "rehearse"):
        need(
            Path(sys.modules[name].__file__).resolve() == DISC / (name + ".py"),
            "wrong sampling reader",
        )
    for path, digest in SOURCES.items():
        need(sha256(path.read_bytes()).hexdigest() == digest, "check software version")


def validated(raw, shared_us):
    """Use original timestamps and lossless decimal signal on the proven subset."""
    rows = list(
        csv.reader(io.StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
    )
    need(rows and rows[0] == FIELDS, "header mismatch")
    for row in rows[1:]:
        need(
            len(row) == 6 and all(DECIMAL.fullmatch(field) for field in row[3:5]),
            "invalid row or photometry",
        )
    receipt, seconds, durations, _ = rehearse.prepare(iter(rows), shared_us)
    times = []
    values = []
    for row in rows[1:]:
        mid, exposure, error = map(int, row[:3])
        if (
            2 * (mid + error) + exposure < 0
            or 2 * (mid - error) - exposure > 2 * rehearse.DURATION
        ):
            continue
        times.append(mid)
        values.append(Decimal(row[3]).as_integer_ratio())
        need(
            exposure == round(1e6 * durations[len(times) - 1]),
            "shutter subset mismatch",
        )
    need(
        times == [round(1e6 * x) for x in seconds] and len(times) == receipt["frames"],
        "time subset mismatch",
    )
    # Decimal denominators have only powers of two and five. A common
    # multiple retains each input value without rounding in decimal context.
    multiple = math.lcm(*(q for _, q in values))
    flux = [p * (multiple // q) * veto.SIGNAL for p, q in values]
    return receipt, times, flux


def coverage(times, flux):
    """Evaluate the same detector on time relative to the rehearsal origin."""
    origin = times[0]
    relative = [z - origin for z in times]
    median = sorted(flux)[(len(flux) - 1) // 2]
    need(
        median > 0
        and 0 < veto.OUTER <= veto.LEFT - veto.BAND
        and veto.INNER - veto.BAND - veto.UNCERTAINTY > 2_000_000,
        "profile geometry",
    )
    bounds = {d: veto.thresholds(median, d) for d in veto.FRACTIONS}
    good = {d: [] for d in bounds}
    outer = {d: [] for d in bounds}
    tags = []
    # Only the prefix-sum reader requires a zero first timestamp. Translate
    # every candidate back before clipping to the physical rehearsal domain.
    for tag, required in veto.candidates(relative, flux):
        t = tag + origin
        if required <= 0:
            tags.append(t)
        if not (veto.LEFT - veto.BAND <= t <= veto.RIGHT + veto.BAND):
            continue
        for d, (steps, ceiling) in bounds.items():
            if required > ceiling:
                continue
            outer[d].append((t - veto.BAND, t + veto.BAND))
            index = bisect_right(steps, -required) - 1
            if index >= 0:
                r = index * veto.STEP
                good[d].append((t - r, t + r))
    pairs = {d: (veto.merge(good[d]), veto.merge(outer[d])) for d in bounds}
    return tags, pairs


def report(tags, pairs):
    """Return closed sets, explicit gap flags and their measures, in integer us."""
    need(set(pairs) == set(veto.FRACTIONS), "missing light fraction")
    span = intervals.R - intervals.L
    full = [[intervals.L, intervals.R]]
    prior_low = prior_high = full
    cases = {}
    for d in veto.FRACTIONS:
        low, high = ([list(v) for v in seq] for seq in pairs[d])
        for parts in (low, high):
            intervals.union(parts, [len(parts), veto.measure(parts)])
        intervals.subset(low, high)
        intervals.subset(low, prior_low)
        intervals.subset(high, prior_high)
        prior_low, prior_high = low, high
        gaps = intervals.gaps(high)
        certain = veto.measure(low)
        impossible = sum(b - a for a, b, _, _ in gaps)
        cases[str(d)] = {
            "guaranteed_us": certain,
            "impossible_us": impossible,
            "undecided_us": span - impossible - certain,
            "all_arrivals": low == full,
            "guaranteed_closed_us": low,
            "outer_closed_us": high,
            "impossible_us_with_endpoint_flags": [list(row) for row in gaps],
        }
    complete = all(cases[d]["all_arrivals"] for d in ("1", "2"))
    status = (
        "REVIEW BLANK"
        if tags
        else ("CONDITIONAL OPTICAL PASS" if complete else "INCOMPLETE OPTICAL COVERAGE")
    )
    return {
        **GATES,
        "status": status,
        "plan_sha256": PLAN,
        "assumptions": "fixed baseline, initial optics only, 1 km impact, no electronics delay",
        "arrival_domain_us": [intervals.L, intervals.R],
        "match_tolerance_us": veto.BAND,
        "blank_tags_us": tags,
        "fractions_by_denominator": cases,
    }


def inspect(raw, shared_us=0):
    protocol()
    screen, times, flux = validated(raw, shared_us)
    result = report(*coverage(times, flux))
    result["screen"] = screen
    return result


def load(path, shared_us):
    try:
        raw = sys.stdin.buffer.read() if str(path) == "-" else path.read_bytes()
        return inspect(raw, shared_us), 0
    except rehearse.Ineligible as exc:
        reason = str(exc)
    except (ArithmeticError, ValueError, OSError, csv.Error, UnicodeError):
        reason = "unreadable clip or failed reference check"
    # Do not include file paths, raw values, names, coordinates or epochs.
    return {**GATES, "status": "WITHHOLD", "reason": reason}, 2


class QuietArguments(argparse.ArgumentParser):
    def error(self, message):
        # argparse normally quotes bad arguments, which can include clip paths.
        raise rehearse.Ineligible(
            "expected one clip and an optional integer --shared-us"
        )


def main():
    p = QuietArguments(prog="camera", description=__doc__, allow_abbrev=False)
    p.add_argument(
        "clip", type=Path, help="local rehearsal CSV or - for standard input"
    )
    p.add_argument(
        "--shared-us",
        default=0,
        type=int,
        help="independently bounded common clock error",
    )
    try:
        args = p.parse_args()
    except rehearse.Ineligible as exc:
        data, code = {**GATES, "status": "WITHHOLD", "reason": str(exc)}, 2
    else:
        data, code = load(args.clip, args.shared_us)
    print(json.dumps(data, indent=2, allow_nan=False, sort_keys=True))
    return code


if __name__ == "__main__":
    sys.exit(main())
