"""Subdivide detector offsets and union intervals in true arrival time."""

from bisect import bisect_left, bisect_right
from collections import defaultdict
from itertools import accumulate

from . import independent, veto
from .filters import H, P, shape, up
from .source import need

LEFT = 3_000_000
RIGHT = 238_000_000


def windows(t, x):
    # A rolling sum and three independent binary-search range sums agree.
    ranges = ((-25000, 25000), (-2750000, -2300000), (2300000, 2750000))
    accum = [0, *accumulate(x)]
    seq = [independent.windows(t, x, l, r) for l, r in ranges]
    rows = []
    for z, center, left, right in zip(t, *seq, strict=True):
        if z < 2750000 or z + 2750000 > t[-1]:
            continue
        for (start, end), pair in zip(ranges, (center, left, right), strict=True):
            a, b = bisect_left(t, z + start), bisect_right(t, z + end)
            need(pair == (accum[b] - accum[a], b - a), "independent averages")
        c, n = center
        u, l = left
        v, r = right
        if n < 3 or l == 0 or r == 0:
            continue
        s, m = (u, l) if u * r <= v * l else (v, r)
        rows.append((z, c, n, s, m))
    return rows


class Ladder:
    def __init__(self, start, curve):
        self.unique = sorted(set(curve))
        need(len(curve) == 800, "offset count")
        # As the cutoff falls, a bitset records every permitted offset cell.
        keys = defaultdict(int)
        for i, val in enumerate(curve):
            keys[val] |= 1 << i
        self.table = [None] * (len(keys) + 1)
        self.table[-1] = ()
        bits = 0
        for i in range(len(keys) - 1, -1, -1):
            bits |= keys[self.unique[i]]
            left = bits
            intervals = []
            while left:
                lo = (left & -left).bit_length() - 1
                rest = left >> lo
                length = (rest ^ (rest + 1)).bit_length() - 1
                hi = lo + length
                intervals.append((start + lo * H, start + hi * H))
                left &= ~(((1 << length) - 1) << lo)
            # Independently evaluate every elementary offset, including index
            # 799. Touching closed cells must have been coalesced.
            reconstructed = [
                j
                for a, b in intervals
                for j in range((a - start) // H, (b - start) // H)
            ]
            need(
                reconstructed
                == [j for j, v in enumerate(curve) if v >= self.unique[i]],
                "offset inversion",
            )
            self.table[i] = tuple(intervals)


def criterion(c, n, s, m, median, denom, flank, ladder):
    # M * level/d >= c/n - (82/100)*(s/m - M*flank/d)
    if s * denom * P <= m * median * flank:
        return ()
    divisor = 100 * n * m * median
    rhs = (100 * c * m - 82 * n * s) * denom * P + 82 * n * m * median * flank
    theta = up(rhs, divisor)
    index = bisect_left(ladder.unique, theta)

    # Check the boundary in original mean-sum coordinates, with no ceiling.
    def qualifies(level):
        mid = c * denom * P - n * median * level
        side = s * denom * P - m * median * flank
        return side > 0 and 50 * m * mid <= 41 * n * side

    need(
        (not index or not qualifies(ladder.unique[index - 1]))
        and (index == len(ladder.unique) or qualifies(ladder.unique[index])),
        "trigger boundary",
    )
    return ladder.table[index]


def combine(parts):
    """An endpoint sweep checks the directly merged closed union."""
    expected = veto.merge(parts)
    changes = defaultdict(int)
    for a, b in parts:
        if a > RIGHT or b < LEFT:
            continue
        a = max(LEFT, a)
        b = min(RIGHT, b)
        need(a <= b, "negative arrival cell")
        changes[a] += 1
        changes[b] -= 1
    result = []
    count = 0
    for x in sorted(changes):
        if not count:
            begin = x
        count += changes[x]
        need(count >= 0, "negative coverage")
        if not count:
            result.append((begin, x))
    need(not count and result == expected, "union disagreement")
    return result


def sets(rows, median, tau, stages, correction):
    start, profile, (rlo, rhi) = shape(tau, stages, correction)
    bounds = []
    for kind, flank in enumerate((rhi, rlo)):
        ladder = Ladder(start, [p[kind] for p in profile])
        arms = []
        for d in (1, 2, 4):
            spans = []
            for z, c, n, s, m in rows:
                for a, b in criterion(c, n, s, m, median, d, flank, ladder):
                    # Invert [a,b] for h=z-T. A segment touching an end of
                    # the domain may retain just the endpoint.
                    spans.append((z - b, z - a))
            arms.append(combine(spans))
        bounds.append(arms)
    result = []
    for low, high in zip(*bounds, strict=True):
        need(veto.merge(low + high) == high, "lower exceeds upper")
        result.append([low, high])
    return result
