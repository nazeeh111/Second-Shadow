"""Floating-point cross-check of signed coplanar examples in inertial 3-space.

Use the rational certificate reader for the bounds. This file only propagates
the listed orbits and a few deliberately changed inputs.
"""

import json
import math
from datetime import datetime
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).resolve().parent


def unit(text):
    h, m, s, d, t, q = map(float, text.split())
    alpha = math.radians(15 * (h + m / 60 + s / 3600))
    dec = math.radians(d + t / 60 + q / 3600)
    return (
        math.cos(dec) * math.cos(alpha),
        math.cos(dec) * math.sin(alpha),
        math.sin(dec),
    )


def cross(u, v):
    x, y, z = u
    a, b, c = v
    return (y * c - z * b, z * a - x * c, x * b - y * a)


def dot(u, v):
    return math.fsum(a * b for a, b in zip(u, v, strict=True))


def rotate(u, n, rad):
    a, b = math.cos(rad), math.sin(rad)
    c = (1 - a) * dot(u, n)
    return tuple(
        a * x + b * y + c * t for x, y, t in zip(u, cross(n, u), n, strict=True)
    )


def check(ok, why):
    if not ok:
        raise ValueError(why)


def rays():
    one = json.loads((HERE.parent / "targets.json").read_bytes())["gm30"]
    two = json.loads((HERE.parents[1] / "epochs/chart.json").read_bytes())
    t = datetime.fromisoformat(one["reference"])
    a, b = map(datetime.fromisoformat, two["span"])
    gap = (a + (b - a) / 2 - t).total_seconds()
    u, v = map(unit, (one["astrometric"], two["astrometric"]))
    w = cross(u, v)
    length = math.hypot(*w)
    axis = tuple(x / length for x in w)
    angle = math.atan2(length, dot(u, v))
    check(abs(dot(axis, u)) + abs(dot(axis, v)) < 1e-11 and gap == 16817, "reference")
    return u, v, axis, gap, angle


def positions(reference, radius, contact, period, side, when):
    # One initial vector rotated using the same angular velocity for both stars.
    u, v, n, gap, angle = reference
    drift = math.tau * side / period
    residual = math.remainder(drift * gap, math.pi)
    phase = (angle - residual) / 2
    start = rotate(u, n, phase)
    values = []
    for target, t in ((u, when[0]), (v, gap + when[1])):
        position = rotate(start, n, drift * t)
        check(abs(math.hypot(*position) - 1) < 2e-13, "motion")
        values.append(radius * (math.hypot(*cross(position, target)) - contact))
    return phase / math.pi, values


def test(doc):
    ref = rays()
    print("Ray angle", round(math.degrees(ref[-1]), 12), "deg, epoch gap", ref[3], "s")
    trials = 0
    for band in ("nominal", "expanded"):
        for name, case in doc["groups"][band]["models"].items():
            a = sum(case["axis_trillionths_km"]) / 2e12
            s = case["coplanar_witness_sense"]
            for kind in ("protrude", "disjoint"):
                ratio = float(Fraction(case[kind]["radius_fraction"]))
                for h, entry in case[kind]["windows"].items():
                    phase, results = positions(
                        ref, a, ratio, entry["period_ms"] / 1000, s, entry["at_s"]
                    )
                    lo, hi = entry["phase_trillionths"]
                    check(lo - 0.01 <= phase * 1e12 <= hi + 0.01, "phase")
                    lo, hi = entry["margin_mm"]
                    check(
                        all(lo - 1e-5 <= x * 1e6 <= hi + 1e-5 for x in results),
                        f"witness {name} {h}",
                    )
                    trials += 1
    # Recenter the starting vector for each sense. This changes the bound.
    for s in (-1, 1):
        _, physical = positions(ref, 56.82, 17.3 / 56.82, 44100, s, (-443, 443))
        print(
            "GM1.1 at 443 s, sense", s, "metres", [round(x * 1000, 5) for x in physical]
        )
        check(
            all(36 < x * 1000 < 37 if s == 1 else -6 < x * 1000 < -5 for x in physical),
            "sense",
        )
    for h, lo in ((600, 44885), (780, 45782)):
        for p in (lo, lo + 1):
            _, physical = positions(ref, 56.82, 17.3 / 56.82, p, -1, (-h, h))
            check(all((x > 0) == (p > lo) for x in physical), "one second")
            print("Width", h, "period", p, "metres", round(max(physical) * 1000, 5))
    check(trials == 300, "number of tests")
    print(trials, "two-date orbit checks. Numerical validation only.")
    return trials


if __name__ == "__main__":
    test(json.loads((HERE / "two.json").read_bytes()))
