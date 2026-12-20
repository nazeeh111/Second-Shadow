"""A local contrast test and a sufficient certificate for every arrival time.

Time labels use integer microseconds. Signals are
decimal photon-count proxies in arbitrary common units. A contrast comparison
is invariant to their positive scale. The proof is conditional on fixed noise.
"""

from bisect import bisect_left, bisect_right
from fractions import Fraction as Q
from functools import cache
from itertools import accumulate, pairwise

from dips.gaps import ports

from .source import need

LEFT, RIGHT = 3_000_000, 238_000_000
BAND = 100_000
CLOSE = 25_000
INNER, OUTER = 2_300_000, 2_750_000
UNCERTAINTY = 5_000 + 12_500
STEP = 250
SCALE = 10**15
SIGNAL = 10**8
PORTS = ("linux", "macos")
FRACTIONS = (1, 2, 4)


def depth():
    """Bracket 1 - 10^(-13/25) by adjacent multiples of 10^-18."""
    n = 10**18
    lo = 0
    hi = n
    while hi - lo > 1:
        m = (lo + hi) // 2
        if (n - m) ** 25 * 10**13 >= n**25:
            lo = m
        else:
            hi = m
    need((n - lo) ** 25 * 10**13 >= n**25 > (n - hi) ** 25 * 10**13, "depth")
    return Q(lo, n), Q(hi, n)


def ceil(p, q=1):
    return -((-p) // q)


@cache
def slopes(name):
    """Outward integer bounds on each exact slope, including the depth."""
    need(name in PORTS, "unregistered template")
    curve = ports.profile(name)
    need(curve.rate * STEP == 1_000_000 and len(curve.data) == 8001, "time grid")
    lo, hi = depth()
    data = tuple(map(Q, curve.data))
    lower = []
    upper = []
    for a, b in pairwise(data):
        m = (b - a) * curve.rate * SCALE
        p, q = sorted((m * lo, m * hi))
        lower.append(p.numerator // p.denominator)
        upper.append(ceil(q.numerator, q.denominator))
    return tuple(lower), tuple(upper)


@cache
def envelope():
    """Include both adjacent slopes when the uncertainty touches a knot."""
    last = (CLOSE + UNCERTAINTY + BAND) // STEP
    first = (CLOSE + UNCERTAINTY) // STEP
    profiles = [slopes(name) for name in PORTS]
    mins = [min(x[0][j] for x in profiles) for j in range(last + 1)]
    prefix = tuple(accumulate(mins, min))[first:]
    upper = max(max(x[1][: last + 1]) for x in profiles)
    need(
        len(prefix) == 401 and 0 < prefix[-1] <= prefix[0] <= upper <= SCALE,
        "disk envelope",
    )
    return prefix, upper


def thresholds(median, denom):
    need(type(median) is int and median > 0 and denom in FRACTIONS, "physical scale")
    g, maximum = envelope()
    # Sort the negatives once. Each lookup then finds the largest certified
    # radius with the comparison still guaranteed after truncation.
    return tuple(-(median * y // (denom * SCALE)) for y in g), ceil(
        median * maximum, denom * SCALE
    )


def candidates(t, x):
    """Integer drop per central point sufficient to attain the 18% threshold."""
    n = len(t)
    need(
        n == len(x) and n > 2 and t[0] == 0 and all(u < v for u, v in pairwise(t)),
        "time order",
    )
    total = [0, *accumulate(x)]

    def mean_sum(p, q):
        a = bisect_left(t, p)
        b = bisect_right(t, q)
        return total[b] - total[a], b - a

    for z in t:
        if z < OUTER or z + OUTER > t[-1]:
            continue
        c, k = mean_sum(z - CLOSE, z + CLOSE)
        if k < 3:
            continue
        a, u = mean_sum(z - OUTER, z - INNER)
        b, v = mean_sum(z + INNER, z + OUTER)
        if min(a, b, u, v) <= 0:
            continue
        level, m = (a, u) if a * v <= b * u else (b, v)
        yield z, ceil(100 * c * m - 82 * level * k, 100 * m * k)


def merge(intervals):
    result = []
    for a, b in sorted(intervals):
        need(a <= b, "inverted arrival range")
        a = max(a, LEFT)
        b = min(b, RIGHT)
        if a > b:
            continue
        if result and a <= result[-1][1]:
            if b > result[-1][1]:
                result[-1] = (result[-1][0], b)
        else:
            result.append((a, b))
    return result


def measure(spans):
    return sum(b - a for a, b in spans)


def inside(spans, at):
    j = bisect_right(spans, (at, RIGHT)) - 1
    return j >= 0 and spans[j][1] >= at


def outcomes(t, x, median):
    """Lower, upper and control sets, all in the same arrival domain."""
    need(
        t[-1] >= 241_000_000 and all(0 < b - a <= 25_000 for a, b in pairwise(t)),
        "fast timing required",
    )
    need(
        OUTER <= LEFT - BAND and INNER - BAND - UNCERTAINTY > 2_000_000,
        "flank geometry",
    )
    ladder = {f: thresholds(median, f) for f in FRACTIONS}
    guaranteed = {f: [] for f in FRACTIONS}
    possible = {f: [] for f in FRACTIONS}
    alerts = []
    for z, q in candidates(t, x):
        if q <= 0:
            alerts.append(z)
        if z < LEFT - BAND or z > RIGHT + BAND:
            continue
        for f, (stairs, maximum) in ladder.items():
            if q > maximum:
                continue
            possible[f].append((z - BAND, z + BAND))
            j = bisect_right(stairs, -q) - 1
            if j >= 0:
                r = STEP * j
                guaranteed[f].append((z - r, z + r))
    blank = merge((v - BAND, v + BAND) for v in alerts)
    bounds = {f: (merge(guaranteed[f]), merge(possible[f])) for f in FRACTIONS}
    prev = RIGHT - LEFT
    for f in FRACTIONS:
        low, high = bounds[f]
        n = measure(low)
        need(
            0 <= n <= measure(high) <= RIGHT - LEFT and n <= prev, "coverage inversion"
        )
        need(merge([*low, *high]) == high, "containment")
        prev = n
    return alerts, blank, bounds
