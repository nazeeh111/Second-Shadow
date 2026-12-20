"""Continuous bounds on a causal one- or two-stage response to the locked profiles."""

from decimal import Decimal, localcontext
from fractions import Fraction
from functools import cache

from . import veto
from .source import need

H = 250
P = 10**15
A = 10**21
FIRST = -12_000
END = 13_000
SUPPORT = 8_000


def up(x, y):
    return -((-x) // y)


def decay(tau):
    """Successive odd and even alternating Taylor sums enclose exp(-H/tau)."""
    need(type(tau) is int and tau >= H, "unstable time constant")
    h = Fraction(H, tau)
    x = term = Fraction(1)
    for j in range(1, 13):
        term *= -h / j
        x += term
    a = x * A
    b = (x - term * h / 13) * A
    lo = b.numerator // b.denominator
    hi = up(a.numerator, a.denominator)
    need(0 < lo <= hi < A and hi * (H + tau) <= A * tau, "filter coefficients")
    return lo, hi


def progress(y, z, s, pole, tau, lower):
    # Both states are monotone in the previous endpoint values and input for
    # exact a. Choose the appropriate extreme of a from the displacement.
    dy = y - s
    dz = (z - s) * tau + dy * H

    def next_state(v, div):
        a = pole[0] if (v >= 0) == lower else pole[1]
        return s + (a * v // div if lower else up(a * v, div))

    return next_state(dy, A), next_state(dz, A * tau)


def excitation(name):
    need(veto.STEP == H and veto.SCALE == P, "units")
    low, high = veto.slopes(name)
    need(len(low) == len(high) == SUPPORT, "template")
    for i in range(FIRST, END):
        j = i if i >= 0 else -i - 1
        yield (low[j], high[j]) if j < SUPPORT else (0, 0)


@cache
def trace(name, tau):
    pole = decay(tau)
    cells = list(excitation(name))
    limit = max(max(abs(a), abs(b)) for a, b in cells)
    # A twice-differentiable function with |z''| <= 4B/tau^2 differs
    # from the linear chord by at most (H^2/8) times this bound.
    padding = up(limit * H * H, 2 * tau * tau)
    one = []
    two = []
    u = v = x = y = 0
    for j, (a, b) in enumerate(cells, FIRST):
        l, m = progress(u, x, a, pole, tau, True)
        h, n = progress(v, y, b, pole, tau, False)
        need(l <= h and m <= n, "state order")
        one.append((min(u, l), max(v, h)))
        step = padding if j >= -SUPPORT else 0
        two.append((min(x, m) - step, max(y, n) + step))
        u, v, x, y = l, h, m, n
    return cells, one, two


def decimal_check(name, tau):
    """A separate sampled implementation of the exact ODE, never used as a proof."""
    with localcontext() as ctx:
        ctx.prec = 64
        need(
            Decimal(decay(tau)[0])
            <= (-Decimal(H) / tau).exp() * A
            <= Decimal(decay(tau)[1]),
            "wrong exponential enclosure",
        )
        stamps = [Decimal(f) * H / tau / 4 for f in range(1, 5)]
        curve = [(u, (-u).exp()) for u in stamps]
        cells, one, two = trace(name, tau)
        for side in (0, 1):
            y = z = Decimal(0)
            for pair, (lo, hi), (a, b) in zip(cells, one, two, strict=True):
                s = Decimal(pair[side])
                for dt, q in curve:
                    first = y * q + s * (1 - q)
                    second = z * q + y * dt * q + s * (1 - q - dt * q)
                    need(
                        lo <= first <= hi and a <= second <= b,
                        "sample outside continuous envelope",
                    )
                y, z = first, second
    return 8 * len(cells)


@cache
def profiles(tau, stages):
    need(stages in (0, 1, 2), "stages")
    left, right = [trace(k, tau)[stages] for k in veto.PORTS]
    return [(min(a, c), max(b, d)) for (a, b), (c, d) in zip(left, right, strict=True)]


def limits(series, start, stop):
    """Both adjoining cells count if an endpoint coincides with a knot."""
    i = up(start, H) - 1 - FIRST
    j = stop // H + 1 - FIRST
    need(0 <= i < j <= len(series), "end of recorded kernel")
    chosen = series[i:j]
    return min(q[0] for q in chosen), max(q[1] for q in chosen)


def shape(tau, stages, correction):
    need(correction in (0, tau * stages), "unregistered delay")
    y = profiles(tau, stages)
    a, b = correction - 100000, correction + 100000
    center = [limits(y, t - 42500, t + H + 42500) for t in range(a, b, H)]
    front = limits(y, a - 2750000 - 17500, b - 2300000 + 17500)
    rear = limits(y, a + 2300000 - 17500, b + 2750000 + 17500)
    return a, center, (min(front[0], rear[0]), max(front[1], rear[1]))
