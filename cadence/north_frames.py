"""Check one local 23 December timing log. No signal or position is accepted."""

import argparse
import csv
import hashlib
import json
from collections import Counter
from datetime import datetime
from pathlib import Path

from field import frames as frame
from regional.clip import endpoint

from . import north, north_check

ZERO = datetime.fromisoformat("2026-12-23T07:12:45Z")
STOP = datetime.fromisoformat("2026-12-23T07:18:15Z")
SPAN = (STOP - ZERO) // frame.US
DOMAIN = b"second-shadow/111927/clock/2026-12-23/v1\0"


def window():
    raw = north.OUT.read_bytes()
    frame.require(
        hashlib.sha256(raw).hexdigest()
        == "b7f641ad09913a5808ebfbbe9ee2bb36b63ce16ba2713ab1277dc41dc8eaf024"
        and raw == north.formatted(),
        "Recheck the regional clock calculation.",
    )
    data = json.loads(raw)
    north_check.proof(data)
    frame.require(
        [v.strftime("%H:%M:%S") for v in (ZERO, STOP)] == data["utc"]
        and SPAN == 330_000_000,
        "Recheck this recording interval.",
    )
    return raw


def minimum(items, span):
    """Return minimum open time in half microseconds over one shared clock offset."""
    if not items:
        return 0
    bound = 2 * items[0].shared
    cuts = {-bound, bound}
    fixed = 0
    edges = []
    for row in items:
        frame.require(row.shared * 2 == bound, "One offset bound is required.")
        mid = 2 * row.mid
        if mid - 2 * row.error >= row.lo and mid + 2 * row.error + row.lo <= 2 * span:
            fixed += 2 * row.lo
            continue
        # At shift q the guaranteed duration is max(0,min(width,2S,
        # q-left,right-q)). Only entry to or exit from its positive
        # support can create a nonconcave break. Inspect those cuts.
        left = -mid - row.lo + 2 * row.residual
        right = 2 * span - mid + row.lo - 2 * row.residual
        if right <= -bound or left >= bound:
            continue
        cuts.update(v for v in (left, right) if -bound <= v <= bound)
        edges.append((left, right, 2 * row.lo))
    result = fixed + min(
        sum(max(0, min(w, 2 * span, q - a, b - q)) for a, b, w in edges) for q in cuts
    )
    frame.require(0 <= result <= 2 * span, "Inconsistent exposure sum.")
    return result


def check(records):
    return read_series(records, 111927, ZERO, STOP, DOMAIN, window())


def read_series(records, event, start, stop, domain, public):
    span = (stop - start) // frame.US
    frame.require(span == 330000000, "Expected one registered 330 s recording.")
    seal = hashlib.sha256(domain + hashlib.sha256(public).digest())

    def lines():
        for j, line in enumerate(records):
            seal.update(line)
            yield line.decode("utf-8-sig" if j == 0 else "utf-8")

    rows = csv.reader(lines(), strict=True)
    frame.require(
        next(rows, None) == frame.COLUMNS, "Expected field/frames.csv header."
    )
    tape = frame.Clip()
    good = []
    counts = Counter()
    faults = set()
    for row in rows:
        frame.require(
            len(row) == 8 and row[0] == "LOCAL" and row[-1] in frame.FLAGS,
            "Use LOCAL and recognized quality labels.",
        )
        flagged = row[-1] != "ok"
        counts[row[-1]] += 1
        if flagged:
            faults.add("flagged")
        data = frame.parse(row[1:-1], start, flagged=flagged)
        if data is not None:
            tape.add(data)
            if not flagged:
                good.append(data)
    faults.update(tape.faults)
    if len(good) < span // 25000:
        faults.add("short")
    duty = None
    if not (faults - {"short"}):
        d = minimum(good, span)
        bound = good[0].shared * 2 if good else 0
        if not endpoint(0, good, bound):
            faults.add("start")
        if not endpoint(span, good, bound):
            faults.add("end")
        if d * 10 < 18 * span:
            faults.add("integrated_duty")
        if good:
            duty = d * 1000000 // (2 * span)
    return {
        "log_commitment": seal.hexdigest(),
        "event": event,
        "quality": dict(counts),
        "duration_seconds": 330,
        "faults": sorted(faults),
        "duty_lower_ppm": duty,
        "passes_timing_only": not faults,
        "field_credit": False,
        "field": "ABSTAIN",
    }


class Private(argparse.ArgumentParser):
    def error(self, message):
        super().error(
            "Check the quoted path, regional packet, header and timing fields. Keep the original private."
        )


if __name__ == "__main__":
    cli = Private(
        prog="python3 -m cadence.north_frames", description=__doc__, allow_abbrev=False
    )
    cli.add_argument("local", type=Path)
    args = cli.parse_args()
    try:
        with args.local.open("rb") as stream:
            response = check(stream)
    except (OSError, UnicodeError, ValueError, csv.Error, ArithmeticError):
        cli.error("invalid")
    print(json.dumps(response, indent=2, sort_keys=True))
    if not response["passes_timing_only"]:
        raise SystemExit(2)
