"""Bound no-secondary phase fractions using the finite reach of every station."""

import argparse
import hashlib
import json
from fractions import Fraction as Q
from functools import cache
from math import comb, isqrt
from pathlib import Path

from epochs.geometry import HIGH, LOW, ensure
from field.catalog import encode
from regional.bounds import RATE
from regional.bounds import R as WGS_A

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
FILE = HERE / "bounds.json"
REV = "887b83c07b5647233ddbd5e67e07ebadf49cd0e8"
PINS = {
    "cadence/east/earth/plan.md": "abba35ad0ad7193246aae2f2a7a78c239715659c2d3bf38982cdd85c10d4f582",
    "cadence/east/forecast.json": "96d5f8fe98aae9c1d1d554c8a509a40eb54a7d6ab24dcb2f4fe09265e22d4356",
    "cadence/east/clock.json": "21a46b1853363e74eae83eedfecfbd049f213c2475260f3a71695cb52aa7e739",
    "event.json": "fd7804339fecfd84d7583732124e0ce65617ef8a86bc834614fc96e5d7ac27a8",
    "gaia/scales.json": "ab23f605292298ded65c2e263bcf36a7611fa1163dc0c0f72403ea9f8abe385f",
    "dr4-protocol.json": "a384697eb15b3a41a39a2d642c4d8b98e1ddb30d9b94ba215a2c4bf53d00c4c4",
    "cadence/targets.json": "6a0e6501ddd0e86906a9cf4f4c826b6ffeb6d3a2c764458e98eb4fd4ac89944b",
}
UNIT = 10**15
PPB = 10**9
REACH = 6400
W = Q("0.47")
G = Q("0.00004")
SPEEDS = ("14.95", "14.50")
ORIENTATIONS = {"edge": (Q(0), Q(0)), "near": (Q("0.010"), Q("0.001"))}


def inputs():
    raw = {}
    for k, h in PINS.items():
        p = ROOT / k
        b = p.read_bytes()
        ensure(
            not p.is_symlink() and hashlib.sha256(b).hexdigest() == h,
            "changed input " + k,
        )
        if k.endswith(".json"):
            raw[k] = json.loads(b, parse_float=Q)
    target = raw["cadence/targets.json"]
    primary = raw["event.json"]
    gm = target["gm30"]
    earlier = raw["cadence/east/forecast.json"]
    definition = ROOT / "protocol.md"
    ensure(
        not definition.is_symlink()
        and hashlib.sha256(definition.read_bytes()).hexdigest()
        == earlier["inputs"]["protocol.md"],
        "changed decision protocol",
    )
    ensure(
        earlier["event"] == 111934
        and earlier["null_action"] == "ABSTAIN"
        and gm["star"] == earlier["star_dr3"]
        and gm["reference"] == "2026-12-30T15:57:13Z"
        and Q(gm["velocity_kms"]) == -Q(SPEEDS[0])
        and Q(gm["primary_km"]) == primary["primary_km"]
        and target["half_window_s"] == 600,
        "different event",
    )
    spin = RATE * HIGH / (180 * 86400)
    heights = raw["cadence/east/clock.json"]["coordinates"]["height_m"]
    ensure(
        heights == [-100, 4000]
        and WGS_A + Q(max(map(abs, heights)), 1000) < REACH
        and REACH * spin < W
        and REACH * spin**2 < G,
        "observer bound",
    )
    return raw


def scale(radius, ratio, convention):
    if convention == "primary":
        return radius, radius
    ensure(convention == "area_equivalent", "size convention")
    r2 = radius**2 / (1 + ratio**2)
    lo = isqrt(UNIT**2 * r2 // 1)
    return Q(lo, UNIT), Q(lo + 1, UNIT)


def models(raw, expanded):
    e = raw["event.json"]
    R = e["primary_km"] / 2
    for row in e["windows"]:
        for k in (4, 8):
            a = row[k] + (row[k + 1] if expanded else 0)
            r = row[k + 2] / 2
            low = max(R + r + 1, row[k] - row[k + 1]) if expanded else a
            ensure(low <= a, "empty interval")
            period = (row[1] - (row[2] if expanded else 0)) * 3600
            yield f"GM{row[0]}.{k // 4}", ((R, R), r / R, a / R, period)
    g = raw["dr4-protocol.json"]
    errors = raw["cadence/targets.json"]["dr4_period_error_h"]
    for case in raw["gaia/scales.json"]["conditional_scales"]:
        j = int(case["branch"]) - 1
        ratio = g["ratios"][j]
        radial = g["relative_radii"][j]
        conv = case["radius_convention"]
        radii = scale(g["primary_radius_km"], ratio, conv)
        for n, p in enumerate(g["periods_h"], 1):
            period = 3600 * (p - (Q(errors[n - 1]) if expanded else 0))
            yield f"DR4.{j + 1}.{conv}.{n}", (radii, ratio, radial, period)


def motion(R, k, period, V):
    n = 2 * HIGH / period
    a = k * R
    v = V - W - a * n
    ensure(
        v > 0 and 2 * R < 3 * v and v * v > (2 * R + 3 * (W + a * n)) * (G + a * n * n),
        "contact interval unproved",
    )
    ensure(a * n < V, "phase map not monotone")


def root(radii, q, k, period, V, b, c, joined):
    """Sine of the positive limiting angle. Divide the test by R squared."""

    def solve(R, pi):
        eta = (W + k * R * 2 * pi / period) / V
        A = k * k * (1 - c * c)
        B = 2 * q * k * (eta + b) if joined else 0
        C = k * k * c * c + (
            2 * q * k * (eta * b * c + c) + q * q - 1 if joined else -((1 - q) ** 2)
        )
        # Clear denominators once. Use the nonnegative integer square root.
        v = A.denominator * Q(B).denominator * C.denominator
        d, e, f = int(A * v), int(B * v), int(C * v)
        ensure(d > 0 and e >= 0, "nonmonotone geometry")
        if f >= 0:
            # The upper envelope already fails at zero reference angle.
            return None
        z = (isqrt((e * e - 4 * d * f) * UNIT**2) - e * UNIT) // (2 * d)

        def residual(x):
            return (d * x + e * UNIT) * x + f * UNIT**2

        ensure(residual(z) <= 0 < residual(z + 1), "sine enclosure")
        return z

    lo, hi = solve(radii[1], HIGH), solve(radii[0], LOW)
    if hi is None:
        ensure(lo is None, "reversed root")
        return None
    ensure(lo is not None, "unresolved at zero")
    return Q(lo, UNIT), Q(hi + 1, UNIT)


@cache
def arcsin(z):
    ensure(0 < z < Q(1, 3), "arcsine domain")
    count = 20
    total = sum(
        Q(comb(2 * j, j), 4**j * (2 * j + 1)) * z ** (2 * j + 1) for j in range(count)
    )
    return total, total + z ** (2 * count + 1) / (1 - z * z)


def pair(lo, hi, scale):
    i = lo * scale // 1
    j = -((-hi * scale) // 1)
    ensure(lo <= hi and 0 <= j - i <= 1, "precision")
    return [i, j]


@cache
def fraction(model, speed, orientation, rule):
    radii, q, k, period = model
    V = Q(speed)
    b, c = ORIENTATIONS[orientation]
    ensure(
        0 < radii[0] <= radii[1] and 0 < q < 1 and k > 1 + q and period > 0,
        "outside family",
    )
    motion(radii[1], k, period, V)
    ensure(rule in ("joined", "nested"), "contact statistic")
    pair_z = root(radii, q, k, period, V, b, c, rule == "joined")
    if pair_z is None:
        return [0, 0], None
    z, w = pair_z
    left = arcsin(z)[0] / HIGH
    right = arcsin(w)[1] / LOW
    # Keep the largest offset and smallest phase on the lower side.
    space_lo = radii[0] * (q + k * (z + b * c))
    space_hi = radii[1] * (q + k * (w + b * c))
    lower = 2 * left - 4 * (REACH + space_hi) / (period * V)
    upper = 2 * right - 4 * (REACH + space_lo) / (period * V)
    ensure(upper < 1, "fraction range")
    p = pair(max(0, lower), max(0, upper), PPB)
    reach = pair(
        period * V * (left - Q(1, 40)) / 2 - space_hi,
        period * V * (right - Q(1, 40)) / 2 - space_lo,
        1000,
    )
    return p, reach


def build():
    raw = inputs()
    tables = {}
    critical = {}
    for setting, wide in (("central", False), ("expanded", True)):
        table = {}
        for name, case in models(raw, wide):
            row = {}
            for speed in SPEEDS:
                result = {}
                for key in ORIENTATIONS:
                    for rule in ("nested", "joined"):
                        rate, limit = fraction(case, speed, key, rule)
                        result[key + "_" + rule] = rate
                        if (
                            name == "GM2.1"
                            and wide
                            and key == "near"
                            and rule == "joined"
                        ):
                            critical[speed] = limit
                row[speed] = result
            table[name] = row
        ensure(
            len(table) == 16
            and set(table) == raw["cadence/east/forecast.json"]["nominal_ppb"].keys(),
            "lost solution",
        )
        tables[setting] = table
    return {
        "event": 111934,
        "contract": REV,
        "inputs": PINS,
        "scope": "Lower bounds for one point star and one shared uniform phase at fixed translation and orbit.",
        "site_reach_km": REACH,
        "motion_limits": ["0.47", "0.00004"],
        "alignment_rad": "0.010",
        "pole_cosine": "0.001",
        "phase_bound_ppb": tables,
        "GM2.1_expanded_near_joined_5pct_reach_m": critical,
        "threshold_ppb": PPB // 20,
        "positive_bound_worst_phase_miss_ppb": PPB,
        "decision": "ABSTAIN",
        "field_credit": False,
        "exclusions": [],
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--record", action="store_true")
    opt = cli.parse_args()
    result = build()
    body = encode(result)
    if opt.record:
        with FILE.open("xb") as out:
            out.write(body)
    ensure(body == FILE.read_bytes(), "changed terrestrial limits")
    print(result["phase_bound_ppb"]["expanded"]["GM2.1"])
    print(result["GM2.1_expanded_near_joined_5pct_reach_m"])
    print(hashlib.sha256(body).hexdigest(), "ABSTAIN")
