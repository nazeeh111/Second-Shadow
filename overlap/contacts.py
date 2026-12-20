"""Replay complete ingress and egress examples. These are simulated rays only.

Floating point and bisection here are illustrations. The phase certificate
relies exclusively on check.py and the geometric argument in README.md.
"""

import json
from itertools import product
from math import cos, hypot, pi, sin, sqrt
from pathlib import Path

HERE = Path(__file__).resolve().parent
V = 14.5
TURN = 2 * pi * 360.98564736629 / (86400 * 360)


def interval(offset, radius, inside=0.0):
    """Resolve both boundaries around a strictly interior sample."""

    def residual(t):
        x, y = offset(t)
        return x * x + y * y - radius * radius

    if not residual(inside) < 0:
        raise ValueError("no strict interior")
    result = []
    for direction in (-1, 1):
        i, o = inside, inside + direction * 3
        if residual(o) <= 0:
            raise ValueError("missing outer bracket")
        for _ in range(42):
            t = (o + i) / 2
            if residual(t) <= 0:
                i = t
            else:
                o = t
        if abs(i - o) > 1.0e-12:
            raise ValueError("contact precision")
        result.append((i + o) / 2)
    return tuple(result)


def fixed(distance, b=2.0):
    R, r = 19.7, 2.15
    p = interval(lambda t: (V * t, b), R)
    m = interval(lambda t: (V * t - distance, b), r, distance / V)
    gap = distance - sqrt(R * R - b * b) - sqrt(r * r - b * b)
    if abs((m[0] - p[1]) * V - gap) > 1.0e-9:
        raise ValueError("chord formula disagreement")
    return {
        "distance_km": distance,
        "offset_km": b,
        "primary_us": [round(x * 1e6) for x in p],
        "moon_us": [round(x * 1e6) for x in m],
        "gap_us": round((m[0] - p[1]) * 1e6),
    }


def moving(k, s, R, P, theta, beta, c, direction, side):
    """At t=0 the moon has an almost grazing closest approach."""
    r, a = k * R, s * R
    omega = direction * 2 * pi / P
    frac = 1 / (1 + k**3)

    def rotate(u, v):
        return a * (u * cos(beta) - v * sin(beta)), a * (u * sin(beta) + v * cos(beta))

    def displacement(t):
        angle = theta + omega * t
        return rotate(sin(angle), c * cos(angle))

    dx, dy = displacement(0)
    vx, vy = rotate(omega * cos(theta), -c * omega * sin(theta))
    # A synthetic rotating station velocity, inside the acceleration bound.
    gx, gy = -0.02, side * 0.46
    wx, wy = V + gx - frac * vx, gy - frac * vy
    ratio = side * 0.9999 * r / hypot(wx, wy)
    u0, v0 = -wy * ratio, wx * ratio

    def site(t):
        sn = sin(TURN * t) / TURN
        cs = 2 * sin(TURN * t / 2) ** 2 / TURN
        return (
            u0 + frac * dx + V * t + gx * sn - gy * cs,
            v0 + frac * dy + gx * cs + gy * sn,
        )

    def relative(t, q):
        x, y = site(t)
        u, v = displacement(t)
        return x - q * u, y - q * v

    start, end = interval(lambda t: relative(t, frac), r)
    first, last = interval(lambda t: relative(t, frac - 1), R)
    overlap = min(end, last) - max(start, first)
    if not 0 < overlap <= end - start < 3:
        raise ValueError("disconnected contact")
    return overlap


def run():
    data = json.loads((HERE / "bounds.json").read_bytes())
    tested = 0
    protruding = 0
    for model in data["models"].values():
        R = model["primary_mm"] / 1.0e6
        k = model["moon_mm"] / model["primary_mm"]
        s = model["orbit_mm"] / model["primary_mm"]
        P = model["period_milliseconds"] / 1000
        for region, (a, b) in data["intervals_ms_from_geocentre"].items():
            for pole, cell in model["coverage_ppm"][region].items():
                p = cell["joined"] / 1e6
                if p == 0:
                    continue
                # Both edges of each arc. Time runs toward the farther phase
                # endpoint (start or stop according to sense and edge sign).
                angle = pi * p / 2 + pi * (b - a) / (1000 * P)
                signs = (-1, 1)
                tilts = (
                    [(0, 0)]
                    if pole == "edge"
                    else list(product((-0.010, 0.010), (-0.001, 0.001)))
                )
                for center, edge, side, sense, (beta, c) in product(
                    (0, pi), signs, signs, signs, tilts
                ):
                    theta = center + edge * angle
                    moving(k, s, R, P, theta, beta, c, sense, side)
                    tested += 1
                    protruding += int(s * abs(sin(theta)) > 1 - k)
    examples = [fixed(19.0), fixed(21.5)]
    if not examples[0]["gap_us"] < 0 < examples[1]["gap_us"]:
        raise ValueError("missing both outcomes")
    return {
        "fixed": examples,
        "moving": tested,
        "protruding_at_least": protruding,
        "physical": False,
        "stations_credited": 0,
        "decision": "ABSTAIN",
    }


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
