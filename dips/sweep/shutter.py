"""Arrival bounds with one admissible extremum for each exposed sample."""

from bisect import bisect_left
from collections import deque
from functools import lru_cache
from itertools import accumulate

from . import causal, veto
from . import filters as kernel
from .source import need

H = 250
R = 70
BINS = 800
P = 10**15
GRID = 10_000
TAU = 125000
NC = 5
NF = 46
LEFT = range(-275, -229)
CENTER = range(-2, 3)
RIGHT = range(230, 276)


def sliding(values, radius):
    """Centered window minima. Only interior entries may be queried."""
    q = deque()
    out = [None] * len(values)
    for i, v in enumerate(values):
        while q and q[0] < i - 2 * radius:
            q.popleft()
        while q and values[q[-1]] >= v:
            q.pop()
        q.append(i)
        if i >= 2 * radius:
            out[i - radius] = values[q[0]]
    return out


def accessible(profile):
    # For an offset bin [j,j+1], use the union [j-70,j+71] or the
    # intersection [j-69,j+70] of all accessible phase intervals.
    # For arbitrary photons include both neighboring bins at endpoints.
    lower = [r[0] for r in profile]
    upper = [r[1] for r in profile]
    min_any = sliding(lower, R + 1)
    min_feasible = sliding(upper, R - 1)
    max_feasible = sliding([-u for u in lower], R - 1)
    max_any = sliding([-u for u in upper], R + 1)
    return list(zip(min_any, min_feasible, max_feasible, max_any, strict=True))


def window_sums(profile, correction):
    need(
        kernel.H == H and P == kernel.P and GRID % H == 0 and correction % H == 0,
        "wrong units",
    )
    data = accessible(profile)
    start = correction // H - BINS // 2 - kernel.FIRST

    def calculate(col, idx, span):
        val = sum(data[idx + n * (GRID // H)][col] for n in span)
        return -val if col >= 2 else val

    rows = [[] for _ in range(4)]
    for j in range(BINS):
        i = start + j
        for col in range(4):
            rows[col].append(
                (
                    calculate(col, i, CENTER),
                    calculate(3 - col, i, LEFT),
                    calculate(3 - col, i, RIGHT),
                )
            )
    return rows


def observations(w):
    t = w.t
    need(
        len(t) == 24_101
        and all(z == i * GRID for i, z in enumerate(t))
        and w.median > 0,
        "10 ms uniform window",
    )
    prefix = list(accumulate(w.values, initial=0))
    body = []
    for i in range(275, len(t) - 275):
        c = prefix[i + 3] - prefix[i - 2]
        l = prefix[i - 229] - prefix[i - 275]
        r = prefix[i + 276] - prefix[i + 230]
        body.append((t[i], c, l, r))
    return body


class Cut:
    """Bit j selects a whole closed offset bin that reaches the cutoff."""

    def __init__(self, values):
        need(len(values) == BINS, "offset size")
        pairs = sorted(enumerate(values), key=lambda p: p[1])
        masks = [0] * (len(values) + 1)
        for i in reversed(range(len(values))):
            masks[i] = masks[i + 1] | (1 << pairs[i][0])
        self.masks = masks
        self.levels = [v for _, v in pairs]

    def above(self, wanted):
        return self.masks[bisect_left(self.levels, wanted)]


def selectors(sums):
    # Central deficit enters with positive sign. Flank deficits subtract
    # contrast and may also destroy positivity.
    return tuple(
        Cut([fn(c, l, r) for c, l, r in sums])
        for fn in (
            lambda c, l, r: 100 * NF * c - 82 * NC * l,
            lambda c, l, r: 100 * NF * c - 82 * NC * r,
            lambda c, l, r: -l,
            lambda c, l, r: -r,
        )
    )


def trigger(c, l, r, scale, m, table):
    f, g, a, b = table
    return (
        f.above(-((scale * (82 * NC * l - 100 * NF * c)) // m))
        & g.above(-((scale * (82 * NC * r - 100 * NF * c)) // m))
        & a.above(((-scale * l) // m) + 1)
        & b.above(((-scale * r) // m) + 1)
    )


def direct(c, l, r, scale, m, sums):
    answer = 0
    for j, (dc, dl, dr) in enumerate(sums):
        lower = min(scale * l - m * dl, scale * r - m * dr)
        if lower > 0 and 50 * NF * (scale * c - m * dc) <= 41 * NC * lower:
            answer |= 1 << j
    return answer


@lru_cache(maxsize=8192)
def runs(bits):
    """Emit half-open index spans. Each becomes a closed time interval."""
    out = []
    while bits:
        first = (bits & -bits).bit_length() - 1
        rest = bits >> first
        n = (rest ^ (rest + 1)).bit_length() - 1
        out.append((first, first + n))
        bits -= ((1 << n) - 1) << first
    return tuple(out)


def intervals(table, sums, rows, median, correction, denominator):
    spans = []
    scale = P * denominator
    for i, (z, c, l, r) in enumerate(rows):
        mask = trigger(c, l, r, scale, median, table)
        if i in (0, len(rows) // 2, len(rows) - 1):
            need(mask == direct(c, l, r, scale, median, sums), "direct trigger")
        if mask:
            top = z + 100_000 - correction
            spans.extend((top - j * H, top - i0 * H) for i0, j in runs(mask))
    return causal.combine(spans)


def intersection(a, b):
    i = j = 0
    result = []
    while i < len(a) and j < len(b):
        x, y = a[i]
        u, v = b[j]
        if max(x, u) <= min(y, v):
            result.append((max(x, u), min(y, v)))
        if y <= v:
            i += 1
        if v <= y:
            j += 1
    return result


def enclose(cells, prior):
    al, ah, pl, ph = cells
    al = veto.merge(al + prior[0])
    ph = intersection(ph, prior[1])
    pl = veto.merge(al + pl)
    ah = intersection(ah, ph)
    need(
        intersection(al, ah) == intersection(al, pl) == al
        and intersection(pl, ph) == pl
        and intersection(ah, ph) == ah,
        "impossible brackets",
    )
    return [al, ah, pl, ph]


def collect(a, b):
    al, ah, pl, ph = [
        intersection(u, v) if j < 2 else veto.merge(u + v)
        for j, (u, v) in enumerate(zip(a, b, strict=True))
    ]
    # Length of the common both-outcomes region. Set differences may be
    # open at the endpoints. Do not convert a zero length to emptiness.
    together = intersection(a[2], b[2])
    excluded = veto.merge(a[1] + b[1])
    contrast = veto.measure(together) - veto.measure(intersection(together, excluded))
    split = veto.measure(pl) - veto.measure(intersection(pl, ah))
    unresolved = veto.measure(ph) - veto.measure(al) - split
    need(0 <= contrast <= split and unresolved >= 0, "partition")
    return [al, ah, pl, ph], (contrast, split, unresolved)
