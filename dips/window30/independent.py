"""Independent arrival recount using direct sample walks and exact rational profiles."""

import base64
import hashlib
import math
import struct
import zlib
from fractions import Fraction
from functools import cache
from itertools import accumulate, pairwise
from pathlib import Path

from dips.sweep.camera_check import SHAPES, direct_sums

L, R = 3_000_000, 327_000_000
CAP = 125_000


def check(ok):
    if not ok:
        raise ValueError("second reader rejected the result")


@cache
def optical():
    n = 10**18
    k = 698004827959798380
    check((n - k) ** 25 * 10**13 >= n**25 > (n - k - 1) ** 25 * 10**13)
    # Build the prefix separately for each archived curve before taking
    # the pointwise minimum. Negative slopes need the upper depth endpoint.
    floors = []
    for name, token in SHAPES.items():
        file = Path(__file__).resolve().parents[1] / "gaps" / (name + "-profile.b64")
        buf = zlib.decompress(
            base64.b64decode(file.read_bytes().strip(), validate=True)
        )
        check(hashlib.sha256(buf).hexdigest() == token)
        deflections = list(map(Fraction, struct.unpack("<8001d", buf)[:1157]))
        bounds = [
            math.floor((b - a) * Fraction(4000 * (k + (b < a)), 1000))
            for a, b in pairwise(deflections)
        ]
        floors.append(list(accumulate(bounds, min)))
    return [min(v) for v in zip(*floors, strict=True)]


def read(times, x):
    check(len(times) == len(x) and all(0 < b - a <= 25000 for a, b in pairwise(times)))
    y = sorted(x)[(len(x) - 1) // 2]
    check(y > 0)
    table = [y * t for t in optical()]
    bands = {d: [] for d in (1, 2, 4)}
    blank = []

    @cache
    def last(q, d):
        goal = q * d * 10**15
        a, b = -1, 225001
        while b - a > 1:
            m = (a + b) // 2
            if table[((42500 + m) * 27) // 6250] >= goal:
                a = m
            else:
                b = m
        return a

    for z, q in direct_sums(times, x):
        if q <= 0:
            blank.append(z)
        for d, entries in bands.items():
            r = last(q, d)
            if r >= 0 and L - 100000 <= z <= R + 100000:
                entries.append((z, r))
    return blank, bands


def complement(tags, h):
    # A pair of optical bounds is applied before the independent
    # localization cut, then interval starts precede ends.
    events = []
    for z, r in tags:
        a = max(z - r, z - 100000, L)
        b = min(z + r - h, z + 100000, R)
        if a <= b:
            events.extend(((a, -1), (b, 1)))
    cursor = L
    depth = 0
    gaps = []
    first = True
    for t, event in sorted(events):
        if depth == 0:
            if t > cursor:
                gaps.append([cursor, t, first, False])
            first = False
        depth -= event
        check(depth >= 0)
        if depth == 0:
            cursor = t
    check(depth == 0)
    if cursor < R:
        gaps.append([cursor, R, first, True])
    return gaps


def verify(times, signal, report):
    blank, bands = read(times, signal)
    lag = report["lag_us"]
    check(
        report["blank_tags_us"] == blank
        and report["arrival_us"] == [L, R]
        and report["field"] == "ABSTAIN"
        and report["physical_false_exclusion_rate"] is None
        and all(
            report[key] is False
            for key in (
                "field_credit",
                "measurement_authenticated",
                "response_calibrated",
            )
        )
    )
    rows = report["fractions_by_denominator"]
    check(set(rows) == {"1", "2", "4"} and type(lag) is int and 0 <= lag <= CAP)
    passed = True
    for d, tags in bands.items():
        tests = rows[str(d)]
        seen = {}

        def holes(h, tags=tags, seen=seen):
            if h not in seen:
                seen[h] = complement(tags, h)
            return seen[h]

        t = tests["limit_us"]
        check(t is None or (type(t) is int and 0 <= t <= CAP and not holes(t)))
        check(tests["censored"] is (t == CAP))
        if t == CAP:
            check(tests["first_failure"] is None)
        else:
            h = 0 if t is None else t + 1
            miss = holes(h)
            check(
                miss
                and tests["first_failure"]
                == {"lag_us": h, "arrival_twice_us": miss[0][0] + miss[0][1]}
            )
        check(set(tests["samples"]) == {str(h) for h in (0, 30000, CAP, lag)})
        for label, case in tests["samples"].items():
            h = int(label)
            missed = holes(h)
            check(
                case["gaps"] == missed
                and (not missed) == (t is not None and h <= t)
                and case["certified_us"] == R - L - sum(v - u for u, v, _, _ in missed)
            )
        if d != 4 and holes(lag):
            passed = False
    expected = (
        "REVIEW BLANK"
        if blank
        else ("CONDITIONAL REHEARSAL PASS" if passed else "INCOMPLETE COVERAGE")
    )
    check(report["status"] == expected)
