"""Independent scan of the local contrast and both coverage bounds.

Only Python's standard library is used. Every sample enters each rolling
sum at most once. This implementation reads neither the generator's slopes
nor its window indices, thresholds or alarm lists.
"""

import base64
import hashlib
import struct
import zlib
from bisect import bisect_left
from functools import cache
from itertools import pairwise
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "gaps"
HASHES = {
    "linux": "b05dff98ecbe608de58b997787ab2f05a5d0d052e9f80276c17314b5baf77b2e",
    "macos": "442d1241a3c49bd67ad378a942020f1e5496e684520b34b28a0c9f72c080baaf",
}
WEIGHT = 10**15


def check(ok):
    if not ok:
        raise ValueError("independent coverage disagreement")


@cache
def optical():
    level = 698004827959798380
    m = 10**18
    check((m - level) ** 25 * 10**13 > m**25 > (m - 1 - level) ** 25 * 10**13)
    floors = []
    maximum = 0
    for name, wanted in HASHES.items():
        data = zlib.decompress(
            base64.b64decode((ROOT / (name + "-profile.b64")).read_bytes())
        )
        check(hashlib.sha256(data).hexdigest() == wanted)
        terms = [v.as_integer_ratio() for v in struct.unpack("<8001d", data)]
        low = []
        for (a, b), (c, d) in pairwise(terms[:572]):
            # The primitive samples and both depth endpoints are exact rationals.
            diff = (c * b - a * d) * 4000 * WEIGHT
            den = b * d * m
            check(diff > 0)
            low.append(diff * level // den)
            maximum = max(maximum, 1 + (diff * (level + 1) - 1) // den)
        floors.append(low)
    steps = tuple(min(min(row[: j + 171]) for row in floors) for j in range(401))
    return steps, maximum


def windows(t, y, left, right):
    """Independent running mean sums inclusive of both boundary samples."""
    a = b = s = 0
    for center in t:
        while b < len(t) and t[b] <= center + right:
            s += y[b]
            b += 1
        while a < b and t[a] < center + left:
            s -= y[a]
            a += 1
        yield s, b - a


def append(spans, tag, r):
    if tag + r < 3000000 or tag - r > 238000000:
        return
    a, b = max(tag - r, 3000000), min(238000000, tag + r)
    # Centers arrive in order. The new interval can cover a suffix of
    # previously disjoint components, even when left endpoints backtrack.
    while spans and spans[-1][1] >= a:
        l, h = spans.pop()
        a = min(l, a)
        b = max(h, b)
    spans.append((a, b))


def audit(t, y):
    check(len(t) == len(y) and t[0] == 0 and t[-1] >= 241000000)
    check(all(0 < t[i] - t[i - 1] <= 25000 for i in range(1, len(t))))
    middle = sorted(y)[(len(y) - 1) // 2]
    check(middle > 0)
    low, high = optical()
    # Traverse a staircase from the broadest candidate to the narrowest.
    rules = {
        q: (
            [u * middle // (WEIGHT * q) for u in reversed(low)],
            (high * middle - 1) // (WEIGHT * q) + 1,
        )
        for q in (1, 2, 4)
    }
    all_hits = []
    controls = []
    sets = {q: ([], []) for q in rules}
    for tag, gap in gaps(t, y):
        if gap <= 0:
            all_hits.append(tag)
            append(controls, tag, 100000)
        if 2900000 <= tag <= 238100000:
            for q, (floors, ceiling) in rules.items():
                j = bisect_left(floors, gap)
                if j < len(floors):
                    append(sets[q][0], tag, 100000 - j * 250)
                if gap <= ceiling:
                    append(sets[q][1], tag, 100000)
    return all_hits, controls, sets


def gaps(t, y):
    streams = [
        windows(t, y, *edges)
        for edges in ((-2750000, -2300000), (-25000, 25000), (2300000, 2750000))
    ]
    for tag, (a, k), (b, n), (c, h) in zip(t, *streams, strict=True):
        if tag < 2750000 or tag > t[-1] - 2750000 or n < 3 or min(k, h, a, c) <= 0:
            continue
        # Test two inequalities instead of selecting a background side.
        gap = max(
            ((50 * b * u - 41 * v * n) - 1) // (50 * u * n) + 1
            for v, u in ((a, k), (c, h))
        )
        yield tag, gap
