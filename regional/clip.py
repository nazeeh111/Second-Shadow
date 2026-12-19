"""Check the supplementary US recording log locally, never as a German station."""

import argparse
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path

import planner
from field import frames as f

from .bounds import HERE, ROOT, START, STOP, clock_enclosure

SPAN = (STOP - START) // f.US
HEADER = f.COLUMNS
DOMAIN = b"Second Shadow / 396 / regional times / v2\0"


def shutter(frame, q):
    """Minimum length in half-us for one given common offset q in half-us."""
    radius = frame.lo
    center = 2 * frame.mid + q
    drift = 2 * frame.residual
    return max(
        0,
        min(
            2 * SPAN,
            2 * radius,
            center + radius - drift,
            2 * SPAN - center + radius - drift,
        ),
    )


def endpoint(boundary, items, bound):
    """Union of bias intervals on which a frame guarantees endpoint illumination."""
    spans = []
    for frame in items:
        width = frame.lo - 2 * frame.residual
        if width >= 0:
            center = 2 * (boundary - frame.mid)
            spans.append((center - width, center + width))
    covered = -bound
    for low, high in sorted(spans):
        if low > covered:
            return False
        if high >= covered:
            covered = high
            if covered >= bound:
                return True
    return False


def integrate(items):
    """Exact minimum of the piecewise affine sum, after pair checks."""
    if not items:
        return 0, False, False
    bound = 2 * items[0].shared
    variable = []
    constant = 0
    offsets = {-bound, bound}
    for frame in items:
        a, b = (
            2 * (frame.mid - frame.error) - frame.lo,
            2 * (frame.mid + frame.error) + frame.lo,
        )
        if b < 0 or a > 2 * SPAN:
            continue
        if a > 0 and b < 2 * SPAN:
            constant += 2 * frame.lo
            continue
        variable.append(frame)
        low = 2 * (frame.residual - frame.mid) - frame.lo
        high = 2 * (SPAN - frame.mid - frame.residual) + frame.lo
        peak = 2 * min(SPAN, frame.lo)
        for q in (low, low + peak, high, high - peak, SPAN - 2 * frame.mid):
            if -bound <= q <= bound:
                offsets.add(q)
    duration = constant + min(sum(shutter(x, q) for x in variable) for q in offsets)
    f.require(0 <= duration <= 2 * SPAN, "inconsistent exposure coverage")
    return duration, endpoint(0, variable, bound), endpoint(SPAN, variable, bound)


def inspect(raw):
    expected = clock_enclosure()
    f.require(expected["duration_s"] * 10**6 == SPAN == 315000000, "changed campaign")
    f.require(
        hashlib.sha256((ROOT / "field/frames.py").read_bytes()).hexdigest()
        == "58e3688ba090dbb24e7b221091c68e64c4cc429391e9b3950b21cfa441df2363",
        "review the frame checker",
    )
    reference = (HERE / "window.json").read_bytes()
    f.require(json.loads(reference) == expected, "window mismatch")
    h = hashlib.sha256(DOMAIN + hashlib.sha256(reference).digest())

    def lines():
        for j, line in enumerate(raw):
            h.update(line)
            yield line.decode("utf-8-sig" if j == 0 else "utf-8")

    rows = csv.reader(lines(), strict=True)
    f.require(next(rows, None) == HEADER, "use the unmodified timing header")
    faults = set()
    quality = Counter()
    clip = f.Clip()
    frames = []
    for record in rows:
        f.require(
            len(record) == 8 and record[0] == "LOCAL" and record[-1] in f.FLAGS,
            "expected one LOCAL clock log with recognized quality codes",
        )
        _, *values, tag = record
        quality[tag] += 1
        flagged = tag != "ok"
        if flagged:
            faults.add("flagged")
        frame = f.parse(values, START, flagged=flagged)
        if frame is not None:
            clip.add(frame)
            if not flagged:
                frames.append(frame)
    faults.update(clip.faults)
    if clip.n < 12600:
        faults.add("short")
    report_duty = not (faults - {"short"})
    duration = 0
    if report_duty:
        duration, start, end = integrate(frames)
        if not start:
            faults.add("start")
        if not end:
            faults.add("end")
        if duration * 10 < 9 * 2 * SPAN:
            faults.add("integrated_duty")
    return {
        "log_commitment": h.hexdigest(),
        "quality": dict(sorted(quality.items())),
        "usable_timing_only": not faults,
        "duty_lower_ppm": duration * 1_000_000 // (2 * SPAN)
        if report_duty and clip.n
        else None,
        "duration_seconds": 315,
        "faults": sorted(faults),
        "scope": "US timing supplement, no station ID or location",
        "coverage_credit": False,
        "field": "ABSTAIN",
    }


def check(path, expect=None):
    with path.open("rb") as raw:
        result = inspect(raw)
    f.require(
        expect is None or result["log_commitment"] == expect, "different recording log"
    )
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path)
    parser.add_argument("--expect", help="previously witnessed commitment")
    args = parser.parse_args()
    try:
        result = check(args.log, args.expect)
    except (OSError, UnicodeError, csv.Error, ValueError, planner.ReturnError) as exc:
        # No path, private content, timing values or names in diagnostic output.
        parser.exit(
            2,
            "ABSTAIN. Unable to verify a LOCAL log or its commitment ("
            + type(exc).__name__
            + ").\n",
        )
    print(json.dumps(result, sort_keys=True, indent=2))
    if not result["usable_timing_only"]:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
