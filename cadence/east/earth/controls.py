"""Direct moving-ray controls for the terrestrial result. No site data or field credit."""

import json
from itertools import product
from math import asin, cos, hypot, pi, sin
from pathlib import Path

HERE = Path(__file__).resolve().parent
R = 19.7
SMALL = 2.15
N = 2 * pi / (14.11 * 3600)
SPIN = 2 * pi * 360.98564736629 / (360 * 86400)


def require(test, reason):
    if not test:
        raise ValueError(reason)


def zero(f, lo, hi):
    require(f(lo) < 0 < f(hi), "unbracketed")
    for _ in range(65):
        mid = (hi + lo) / 2
        if f(mid) > 0:
            hi = mid
        else:
            lo = mid
    return (hi + lo) / 2


def equality(error):
    """Direct 1D roots when the projected disks just touch during the passage."""
    speed = 14.95
    a = 139.33
    ingress = -SMALL / speed
    phase = asin((R + SMALL + error) / a) - N * ingress

    def exit_function(t):
        return speed * t + a * sin(phase + N * t) - R

    return ingress - zero(exit_function, -3, 2)


def passage(speed, axis, f, sign, phase, angle, tilt, impact, x, shift):
    """Choose the transverse translation to realize a specified lunar minimum.

    At the chosen instant, the projected site vector is (x,0) with
    derivative (0, x*SPIN). Both the station and the moon move. Generate
    the unknown transverse path offset only after bracketing that instant.
    """

    def relative(t):
        a = phase + sign * N * (t - shift)
        dx = axis * sin(a)
        dy = axis * tilt * cos(a)
        vx = axis * sign * N * cos(a)
        vy = -axis * tilt * sign * N * sin(a)
        c, s = cos(angle), sin(angle)
        return dx * c - dy * s, dy * c + dx * s, vx * c - vy * s, vy * c + vx * s

    def position(t):
        dx, dy, vx, vy = relative(t)
        along = speed - f * vx
        normal = SPIN * x - f * vy
        d = hypot(along, normal)
        u = speed * (t - shift) + x - f * dx
        return u + impact * normal / d, impact * along / d + f * dy

    t = zero(lambda v: position(v)[0], shift - 480, shift + 480)
    offset = position(t)[1]

    def distances(delta):
        a, b, _, _ = relative(t + delta)
        h = SPIN * delta
        loc = speed * (t + delta - shift) + x * cos(h)
        transverse = offset + x * sin(h)
        px = loc + (1 - f) * a
        py = transverse + (1 - f) * b
        return hypot(loc - f * a, transverse - f * b), hypot(px, py), px, py

    lunar, primary, px, py = distances(0)
    require(abs(lunar - abs(impact)) < 1e-8 and lunar < SMALL, "missing target chord")
    require(max(abs(t), abs(t - shift)) < 550 and abs(x) <= 6400, "outside support")
    for dt in (-0.01, 0.01):
        require(distances(dt)[0] > lunar + 0.003, "wrong minimum")
    return t, primary, px, py


def fixed_site(limit):
    """Move only the common track, keeping both trajectories on the same clock."""
    V = 14.95
    x = 300
    at = -x / V
    a = 139.33
    b = 0.01
    tilt = 0.001
    speed = V - 0.47 - a * N

    def distances(t, shift, f):
        alpha = 0.07 + N * t
        dx = a * (sin(alpha) * cos(b) - tilt * cos(alpha) * sin(b))
        dy = a * (sin(alpha) * sin(b) + tilt * cos(alpha) * cos(b))
        h = SPIN * (t - at)
        u = V * (t - shift) + x * cos(h) - f * dx
        v = x * sin(h) - f * dy
        return u, v, hypot(u + dx, v + dy)

    result = []
    for f in (0, 0.5, 1):
        for shift in (-85, 0, 35, 120):
            require(abs(0.07 + N * shift) < limit, "outside certified phase")
            instant = zero(lambda t, s=shift, k=f: distances(t, s, k)[0], -160, 160)
            u, v, primary = distances(instant, shift, f)
            require(abs(u) < 1e-8 and primary < R, "displaced ray")
            if shift == 120:
                # Any moon hit must be this close to the along-zero.
                dt = (SMALL + abs(u)) / speed
                require(abs(v) - (0.47 + a * N) * dt > SMALL, "unresolved moon miss")
            else:
                require(hypot(u, v) < SMALL, "expected simultaneous contact")
            result.append(round(abs(v), 6))
    return result


def protrusion():
    """The moon can extend a disappearance within the central 5% phase arc."""

    def distance(t):
        h = SPIN * (t - 410)
        x = 14.95 * t - 6127.4 * cos(h)
        y = -6127.4 * sin(h)
        shift = 139.33 * sin(0.0499 * pi / 2 + N * t)
        return hypot(x, y), hypot(x + shift, y)

    moon, primary = distance(409.85)
    require(moon < SMALL and primary < R, "no overlap")
    moon, primary = distance(410)
    require(moon < SMALL and primary > R, "missing protrusion")
    require(distance(410.01)[0] > SMALL, "missing lunar exit")
    end1 = zero(lambda t: distance(t)[1] - R, 409.85, 410)
    end2 = zero(lambda t: distance(t)[0] - SMALL, 410, 410.01)
    return round(1000 * (end2 - end1), 6)


def verify():
    body = json.loads((HERE / "bounds.json").read_bytes())
    rates = body["phase_bound_ppb"]["expanded"]["GM2.1"]
    count = 0
    margin = R
    for speed, axis, f, s, p, b, c, h, x in product(
        (14.5, 14.95),
        (70.23, 139.33),
        (0, 0.5, 1),
        (-1, 1),
        (-1, 1),
        (-0.01, 0.01),
        (-0.001, 0.001),
        (-2.149999, 2.149999),
        (-6399.999, 6399.999),
    ):
        maximum = rates[f"{speed:.2f}"]["near_joined"][0] / 1e9
        items = (speed, axis, f, s, p * pi * maximum / 2, b, c, h, x)
        t, d, _, _ = passage(*items, 0)
        require(d <= R, "disjoint at lunar minimum")
        margin = min(margin, R - d)
        for shift in (-85, 35):
            u, z, _, _ = passage(*items, shift)
            require(abs(u - t - shift) < 1e-8 and abs(z - d) < 1e-8, "time origin")
        count += 1
    # Rotate that edge-on projected line by a quarter turn. Any possible
    # primary contact must occur near the time quantified by the along speed.
    p = rates["14.95"]["near_joined"][0] * pi / 2e9
    _, d, px, py = passage(14.95, 139.33, 0, 1, p, pi / 2, 0, 2.149999, -6399.999, 0)
    slope = 0.47 + 139.33 * N
    duration = (R + abs(px)) / (14.95 - slope)
    miss = abs(py) - slope * duration - R
    require(d > R and miss > 0, "transverse case should miss the primary")
    early, touch, late = (equality(x) for x in (-0.001, 0, 0.001))
    require(early < 0 < late and abs(touch) < 1e-12, "contact sign")
    return {
        "grazing_cases": count,
        "time_origin_checks": count * 2,
        "fixed_site_crossings_km": fixed_site(p),
        "uninterrupted_extension_ms": protrusion(),
        "min_primary_margin_m": round(margin * 1000, 4),
        "transverse_miss_margin_m": round(miss * 1000, 4),
        "gap_us": [round(d * 1e6, 4) for d in (early, touch, late)],
    }


if __name__ == "__main__":
    print(verify(), "Numerical controls only. ABSTAIN.")
