"""Second reader of the rehearsal's closed arrival sets from integer sample sums.

Does not call the private parser or use the detector, score code, prefix sums,
veto radii, component union, published aggregate controls or reported trials.
"""

import base64
import hashlib
import json
import math
import struct
import zlib
from collections import defaultdict
from fractions import Fraction
from functools import cache
from itertools import pairwise

from .source import HERE, need

START = 3_000_000
END = 238_000_000
SHAPES = {
    "linux": "b05dff98ecbe608de58b997787ab2f05a5d0d052e9f80276c17314b5baf77b2e",
    "macos": "442d1241a3c49bd67ad378a942020f1e5496e684520b34b28a0c9f72c080baaf",
}


@cache
def extrema():
    """Form a directed prefix table from signed binary64 primitive increments."""
    n = 10**18
    k = 698004827959798380
    need((n - k) ** 25 * 10**13 >= n**25 > (n - k - 1) ** 25 * 10**13, "depth interval")
    low = []
    high = []
    for name, digest in SHAPES.items():
        path = HERE.parent / "gaps" / (name + "-profile.b64")
        buf = zlib.decompress(
            base64.b64decode(path.read_bytes().strip(), validate=True)
        )
        need(hashlib.sha256(buf).hexdigest() == digest, "changed profile")
        y = struct.unpack("<8001d", buf)
        for i in range(571):
            # Include the segment starting at the far endpoint of the band.
            step = Fraction(y[i + 1]) - Fraction(y[i])
            a, b = sorted((step * 4000 * k / n, step * 4000 * (k + 1) / n))
            if i == len(low):
                low.append(math.floor(a * 10**15))
            else:
                low[i] = min(low[i], math.floor(a * 10**15))
            high.append(math.ceil(b * 10**15))
    return [min(low[: 171 + j]) for j in range(401)], max(high)


def continuous(ranges):
    """Sweep starts before ends at equal times so isolated points survive."""
    events = defaultdict(lambda: [0, 0])
    for left, right in ranges:
        lo, hi = max(START, left), min(END, right)
        if lo <= hi:
            events[lo][0] += 1
            events[hi][1] += 1
    covered = []
    n = 0
    for t, (opening, closing) in sorted(events.items()):
        if n == 0:
            need(opening > 0, "unbalanced endpoints")
            a = t
        n += opening - closing
        need(n >= 0, "negative depth")
        if n == 0:
            covered.append([a, t])
    need(n == 0, "unclosed set")
    return covered


def direct_sums(t, x):
    """Walk outward from every tag. No time origin assumption on a clip."""
    for i, z in enumerate(t):
        if z - t[0] < 2_750_000 or t[-1] - z < 2_750_000:
            continue
        flank = []
        core = [x[i]]
        for step in (-1, 1):
            values = []
            j = i + step
            while 0 <= j < len(t) and (t[j] - z) * step <= 2_750_000:
                u = abs(t[j] - z)
                if u <= 25_000:
                    core.append(x[j])
                elif u >= 2_300_000:
                    values.append(x[j])
                j += step
            if not values or sum(values) <= 0:
                break
            flank.append(Fraction(sum(values), len(values)))
        if len(core) >= 3 and len(flank) == 2:
            yield (
                z,
                math.ceil(
                    Fraction(sum(core), len(core)) - Fraction(41, 50) * min(flank)
                ),
            )


def independent(t, x):
    need(
        len(t) == len(x) and all(0 < b - a <= 25000 for a, b in pairwise(t)), "cadence"
    )
    minimum, maximum = extrema()
    y = sorted(x)[(len(t) - 1) // 2]
    floor = {}
    ceiling = {}
    for d in (1, 2, 4):
        floor[d] = [v * y // (d * 10**15) for v in minimum]
        ceiling[d] = math.ceil(Fraction(maximum * y, d * 10**15))
    blank = []
    ranges = {d: ([], []) for d in floor}
    for z, threshold in direct_sums(t, x):
        if threshold <= 0:
            blank.append(z)
        for d, (lower, upper) in ranges.items():
            if threshold <= ceiling[d]:
                upper.append((z - 100_000, z + 100_000))
            vals = floor[d]
            if vals[0] < threshold:
                continue
            a, b = 0, len(vals)
            while b - a > 1:
                i = (a + b) // 2
                if vals[i] >= threshold:
                    a = i
                else:
                    b = i
            lower.append((z - 250 * a, z + 250 * a))
    return blank, {
        str(d): [continuous(low), continuous(high)] for d, (low, high) in ranges.items()
    }


def compare(t, x, report):
    blank, zones = independent(t, x)
    need(
        blank == report["blank_tags_us"]
        and set(zones) == set(report["fractions_by_denominator"]),
        "different control or cohort",
    )
    need(
        report["field"] == "ABSTAIN"
        and all(
            report[k] is False
            for k in (
                "field_credit",
                "measurement_authenticated",
                "injection_attestation",
                "response_calibrated",
            )
        ),
        "unsupported evidence",
    )
    all_ok = True
    for d, (safe, outer) in zones.items():
        row = report["fractions_by_denominator"][d]
        need(
            row["guaranteed_closed_us"] == safe and row["outer_closed_us"] == outer,
            "different coverage",
        )
        covered = sum(b - a for a, b in safe)
        allowed = sum(b - a for a, b in outer)
        ok = safe == [[START, END]]
        if d != "4" and not ok:
            all_ok = False
        left = [START] + [b for _, b in outer]
        right = [a for a, _ in outer] + [END]
        holes = [
            [a, b, i == 0, i == len(outer)]
            for i, (a, b) in enumerate(zip(left, right, strict=True))
            if a < b
        ]
        need(
            row["all_arrivals"] == ok
            and row["guaranteed_us"] == covered
            and row["impossible_us"] == END - START - allowed
            and row["undecided_us"] == allowed - covered
            and row["impossible_us_with_endpoint_flags"] == holes,
            "inconsistent gap",
        )
    need(
        report["status"]
        == (
            "REVIEW BLANK"
            if blank
            else (
                "CONDITIONAL OPTICAL PASS" if all_ok else "INCOMPLETE OPTICAL COVERAGE"
            )
        ),
        "wrong decision",
    )
    return hashlib.sha256(
        json.dumps([blank, zones], sort_keys=True, separators=(",", ":")).encode(
            "ascii"
        )
    ).hexdigest()
