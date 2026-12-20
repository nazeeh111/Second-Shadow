"""Bound the frozen local X=0 crossing, not a new physical ephemeris."""

from fractions import Fraction as F
from math import ceil, floor, isqrt

from regional import bounds as b

TICKS = 1_000_000
LIMIT = F(6420)
MAX_DRIFT = F(47, 100)
RATE = b.RATE / 86400


def product(*intervals):
    lo = hi = 1
    for low, high in intervals:
        corners = lo * low, lo * high, hi * low, hi * high
        lo, hi = min(corners), max(corners)
    return lo, hi


def point(angle):
    """Enclose sin(angle in degrees) by reducing to one closed quadrant."""
    turn, u = divmod(angle, 90)
    lo, hi = b.sine(90 - u if turn % 2 else u)
    return (-hi, -lo) if turn % 4 >= 2 else (lo, hi)


def sine(lo, hi):
    """Include interior extrema, including when the interval crosses a full turn."""
    b.need(lo <= hi, "inverted range")
    if hi - lo >= 360:
        return -1, 1
    ends = [point(lo), point(hi)]
    ends.extend(point(90 * j) for j in range(ceil(F(lo, 90)), floor(F(hi, 90)) + 1))
    return min(a for a, _ in ends), max(c for _, c in ends)


def normal(s):
    u = b.R**2 / (1 - b.E2 * s**2)
    n = isqrt(floor(u * b.D**2))
    return F(n, b.D), F(n + 1, b.D)


def geodetic(lat, height):
    sp = point(lat)
    n = normal(min(abs(v) for v in sp))[0], normal(max(abs(v) for v in sp))[1]
    if sp[0] <= 0 <= sp[1]:
        n = b.R, n[1]
    h = (height / 1000,) * 2
    radial = product(b.plus(n, h), point(90 + lat))
    axis = product(b.plus(product(n, (1 - b.E2,) * 2), h), sp)
    return radial, axis


def outward(interval):
    return floor(interval[0] * TICKS), ceil(interval[1] * TICKS)


def enclose(lat, lon, height, radius_m):
    """Seconds relative to CA. Inputs are exact integers or rational numbers."""
    b.need(
        all(isinstance(v, (int, F)) for v in (lat, lon, height, radius_m)),
        "exact values required",
    )
    lat, lon, height, radius_m = map(F, (lat, lon, height, radius_m))
    b.need(-90 <= lat <= 90 and -180 <= lon <= 180, "coordinate range")
    b.need(-1000 <= height <= 10000 and 0 <= radius_m <= 10000, "site envelope")
    # N <= R/sqrt(1-e^2). Add at most 10 km each for height and survey radius.
    b.need(
        (LIMIT - 20) ** 2 * (1 - b.E2) > b.R**2 and LIMIT < 450 * b.SPEED,
        "root bracket",
    )
    b.need(LIMIT * RATE * b.PI[1] / 180 < MAX_DRIFT < b.SPEED, "contraction")
    rho, z = geodetic(lat, height)
    sd, cd = point(b.DEC), point(90 + b.DEC)
    sp, cp = point(b.PA), point(90 + b.PA)
    # Start with a bracket valid for all supported sites and rotate each candidate
    # station with Earth. An interval image intersected with its input retains the root.
    interval = -450, 450
    for _ in range(13):
        lo, hi = (b.SHIFT + lon + RATE * t for t in interval)
        east = product(rho, sine(lo, hi))
        north = b.negative(product(z, cd), product(rho, sd, sine(lo + 90, hi + 90)))
        # v in geometry.py is negative. The along-track unit vector has norm one.
        along = b.negative(product(north, sp), product(east, cp))
        ball = radius_m / 1000
        times = (along[0] - ball) / b.SPEED, (along[1] + ball) / b.SPEED
        a, c = outward(times)
        nxt = max(interval[0], F(a, TICKS)), min(interval[1], F(c, TICKS))
        b.need(nxt[0] <= nxt[1], "inconsistent root")
        if nxt == interval:
            break
        interval = nxt
    return interval
