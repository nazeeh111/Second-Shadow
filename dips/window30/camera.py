"""Local sensitivity rehearsal for a separate quiet 330-second clip. Never field credit."""

import csv
import io
import json
import math
import re
import sys
from decimal import Decimal, InvalidOperation
from hashlib import sha256
from pathlib import Path

from dips.sweep import camera
from dips.sweep.source import need

from . import delays

PLAN = "640ac668403e7ce68514aca24e1abb8a855e66be87cbcb2bb1936630d412f7a8"
MAX_BYTES = 16 * 1024 * 1024
CLOCK = re.compile(r"-?[0-9]{1,12}")
TEST = camera.rehearse


def parse(blob, shared):
    need(type(blob) is bytes and 0 < len(blob) <= MAX_BYTES, "clip size")
    need(type(shared) is int and 0 <= shared <= 5000, "common error")
    records = csv.reader(io.StringIO(blob.decode("utf-8-sig"), newline=""), strict=True)
    need(next(records, None) == camera.FIELDS, "format")
    t, e, c = [], [], []
    stamps = []
    ratios = []
    max_step = 0
    duty = 1_000_000
    min_snr = 10**9
    for row in records:
        need(
            len(row) == 6
            and row[-1] == "ok"
            and all(CLOCK.fullmatch(v) for v in row[:3])
            and all(len(v) <= 128 and camera.DECIMAL.fullmatch(v) for v in row[3:5]),
            "invalid row or flag",
        )
        mid, d, error = map(int, row[:3])
        need(20000 <= d <= 25000 and shared <= error <= 5000, "exposure or clock")
        _, snr = TEST.photometry(*row[3:5])
        if t:
            high, adjacent = TEST.spacing(
                mid - t[-1], e[-1], d, c[-1] - shared, error - shared
            )
            max_step = max(high, max_step)
            duty = min(duty, adjacent)
        min_snr = min(snr, min_snr)
        t.append(mid)
        e.append(d)
        c.append(error)
        if 2 * (mid + error) + d >= 0 and 2 * (mid - error) - d <= 2 * delays.SPAN:
            stamps.append(mid)
            ratios.append(Decimal(row[3]).as_integer_ratio())
    need(
        len(stamps) >= 13200
        and 2 * (t[0] + c[0]) <= e[0]
        and 2 * (t[-1] - c[-1]) + e[-1] >= 2 * delays.SPAN,
        "short rehearsal",
    )
    opened = TEST.window_open(t, e, c, shared, delays.SPAN)
    need(10 * opened >= 18 * delays.SPAN, "low total duty")
    multiple = math.lcm(*(q for _, q in ratios))
    values = [p * (multiple // q) * 10**8 for p, q in ratios]
    median = sorted(values)[(len(values) - 1) // 2]
    need(max(values) < 10**6 * median, "photometric scale")
    screen = {
        "frames": len(stamps),
        "recorded": len(t),
        "shared_us": shared,
        "worst_clock_us": max(c),
        "max_interval_us": max_step,
        "window_min_duty_ppm": 1_000_000 * opened // (2 * delays.SPAN),
        "pair_min_duty_ppm": duty,
        "min_snr_milli": min_snr,
    }
    return screen, stamps, values


def inspect(blob, shared, lag):
    camera.protocol()
    need(
        sha256(Path(__file__).with_name("plan.md").read_bytes()).hexdigest() == PLAN,
        "wrong plan",
    )
    screen, t, x = parse(blob, shared)
    report = delays.decision(t, x, lag)
    from . import independent

    independent.verify(t, x, report)
    return {**report, "screen": screen, "plan": PLAN, "independent_check": True}


def run(path, shared, lag):
    try:
        if path == "-":
            raw = sys.stdin.buffer.read(MAX_BYTES + 1)
        else:
            with open(path, "rb") as f:
                raw = f.read(MAX_BYTES + 1)
        return inspect(raw, shared, lag)
    except (
        OSError,
        ValueError,
        ArithmeticError,
        UnicodeError,
        csv.Error,
        InvalidOperation,
        TEST.Ineligible,
    ):
        return {
            **delays.STATUS,
            "status": "WITHHOLD",
            "reason": "Recording, clock, software or independent check failed.",
        }


def main():
    parser = camera.QuietArguments(
        prog="window30", description=__doc__, allow_abbrev=False
    )
    parser.add_argument("quiet_clip", help="six-column rehearsal CSV or - for stdin")
    parser.add_argument("--shared-us", type=int, default=0)
    parser.add_argument(
        "--lag-us",
        type=int,
        required=True,
        help="independently supported upper delay in microseconds, 0 to 125000",
    )
    try:
        args = parser.parse_args()
    except TEST.Ineligible:
        reply = {
            **delays.STATUS,
            "status": "WITHHOLD",
            "reason": "Supply a clip and integer limits.",
        }
    else:
        reply = run(args.quiet_clip, args.shared_us, args.lag_us)
    print(json.dumps(reply, sort_keys=True, separators=(",", ":")))
    if reply["status"] == "WITHHOLD":
        raise SystemExit(2)


if __name__ == "__main__":
    main()
