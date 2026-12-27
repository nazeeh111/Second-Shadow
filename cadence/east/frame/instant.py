"""Angle at a printed second versus angle at a minimum. No time correction."""

import argparse
import itertools
import json
import math
from fractions import Fraction as F

from . import compare as c

HOME = c.HOME
RESULT = HOME / "instants.json"
REG = "7d0f4be1abee2cd11a09ab4dc95b9fb75c67f050"
PIN = "3253e21f5cac811081c6314f7f517618dcab1e1c8e28bacc6dc7d27d99e5c2f1"
DIRECT = "b9ce2475421f359ac5bafcd6a45d758e666ff91698ebc8b5fc925ae406a93dab"
# One step is a millionth of a milliarcsecond. Slopes use seconds.
U = 10**6
NS = 10**9
EPS = 4000
LABELS = ("dr3", "dr4_association")
LO = F(1075, 1000)
HI = F(1085, 1000)


def slope(degrees):
    """Round tan upward and downward. All angles here lie between 0 and .02 rad."""
    pi = F("3.141592653589793238462643383279")
    x = degrees * pi / 180
    y = degrees * (pi + F(1, 10**30)) / 180
    c.check(0 < x <= y < F(1, 50), "quadrant")

    # Consecutive partial sums of alternating series enclose sine and cosine.
    def partial(z, even, last):
        return sum(
            (-1) ** j * z ** (2 * j + even) / math.factorial(2 * j + even)
            for j in range(last + 1)
        )

    a = partial(x, 1, 3) / partial(x, 0, 4)
    b = partial(y, 1, 4) / partial(y, 0, 3)
    return F(math.floor(a * 10**15), 10**15), F(math.ceil(b * 10**15), 10**15)


def knots(raw, tag):
    xy = []
    for t in (-1, 0, 1):
        rays = raw["samples"][str(t)]["directions"]
        delta = c.diff(rays["jpl"]["iau2006"], rays[tag]["iau2006"])
        xy.append(tuple(round(x * U) for x in delta))
    return xy


def affine(a, b, t):
    return tuple(x + (y - x) * t for x, y in zip(a, b, strict=True))


def vector(nodes, t):
    return affine(nodes[1], nodes[0 if t < 0 else 2], abs(t))


def display(nodes, t):
    x, y = vector(nodes, t)
    return [round(math.hypot(x, y) / U, 6), round(math.degrees(math.atan2(x, y)), 7)]


def velocities(nodes):
    return [
        tuple(y - x for x, y in zip(a, b, strict=True))
        for a, b in itertools.pairwise(nodes)
    ]


def endpoint(nodes, angle):
    """Outward integer ns for x(t)=tan(angle)y(t), on the left segment."""
    x, y = nodes[1]
    vx, vy = velocities(nodes)[0]
    limits = []
    for q in slope(angle):
        den = vx - vy * q
        c.check(den < 0, "angle is not decreasing")
        t = (y * q - x) / den
        c.check(-F(1, 2) < t < 0, "left crossing absent")
        limits.append(NS * t)
    lo, hi = math.floor(min(limits)), math.ceil(max(limits))
    c.check(hi - lo == 1, "endpoint not resolved to one nanosecond")
    return [lo, hi]


def minimum(nodes):
    x, y = nodes[1]
    choices = []
    for sign, (a, b) in zip((-1, 1), velocities(nodes), strict=True):
        t = F(-(x * a + y * b), a * a + b * b)
        t = sign * min(F(1, 2), max(0, sign * t))
        choices.append((sum(v * v for v in vector(nodes, t)), t))
    _, t = min(choices)
    return t


def audit_range(nodes):
    """For *any* points in the stress boxes, a matching bearing is inbound."""
    q = slope(LO)[0]
    r = slope(HI)[1]
    tests = []
    for vx, vy in velocities(nodes):
        # Dot product / y = vy + (x/y) vx, hence use least admissible x/y.
        top = vy + 2 * EPS + q * (vx + 2 * EPS)
        c.check(
            vx + 2 * EPS < 0 and vy - 2 * EPS > 0 and top < 0,
            "stationarity not excluded",
        )
        tests.append(math.ceil(top))
    for i, (x, y) in enumerate(nodes):
        c.check(y > EPS, "north sign")
        if i == 0:
            c.check(x - EPS > r * (y + EPS), "missing early crossing")
        else:
            c.check(x + EPS < q * (y - EPS), "missing late crossing")
    # A bound on root displacement from the maximum perturbation of x-qy.
    vx, vy = velocities(nodes)[0]
    change = NS * EPS * (1 + r) / (-vx + vy * q)
    return {"derivative_upper_units_s": tests, "crossing_error_ns": math.ceil(change)}


def position(raw, table, fits, tag, t):
    """Interpolate both apparent directions in angle coordinates, then use the sphere."""
    pair = [raw["samples"][str(j)]["directions"] for j in (0, -1 if t < 0 else 1)]
    transformed = [
        affine(pair[0][key]["iau2006"], pair[1][key]["iau2006"], abs(float(t)))
        for key in (tag, "jpl")
    ]
    before = c.radians(table[1][1:3])
    after = c.radians(table[0 if t < 0 else 2][1:3])
    star = c.radians(c.direct.catalogue_star(fits[tag]))
    body = affine(before, after, abs(float(t)))
    result = c.round_test(star, body, *transformed)
    result["spherical"] = c.compact(c.angles(transformed[1], transformed[0]))
    return result


def characterize(raw, table, fits, tag):
    nodes = knots(raw, tag)
    first, last = endpoint(nodes, HI), endpoint(nodes, LO)
    closest = minimum(nodes)
    c.check(first[1] < last[0] < 0 < closest * NS, "event order")
    t0, t1 = F(first[0], NS), F(last[1], NS)
    # The squared distance is convex and decreasing on the extension of
    # the interval to the two rounded outer endpoints.
    vx, vy = velocities(nodes)[0]
    x, y = vector(nodes, t1)
    c.check(x * vx + y * vy < 0, "distance no longer decreases")
    spans = [display(nodes, t)[0] for t in (t0, t1)]
    c.check(151.51 < spans[1] < spans[0] < 152.49, "separation")
    args = [position(raw, table, fits, tag, t) for t in (t0, t1)]
    # Eight signed residuals are affine. Extreme absolute errors occur at endpoints.
    margin = min(r["smallest_fraction_left"] for r in args)
    c.check(margin > 0.01, "display conflicts")
    milliseconds = list(
        range(math.ceil(first[1] / 10**6), math.floor(last[0] / 10**6) + 1)
    )
    mid = min(milliseconds, key=lambda m: abs(2 * m * 10**6 - first[1] - last[0]))
    sample = F(mid, 1000)
    test = position(raw, table, fits, tag, sample)
    c.check(
        test["angle_inside"] and test["separation_inside"] and test["all_eight_inside"],
        "false witness",
    )
    mins = [math.floor(closest * NS), math.ceil(closest * NS)]
    return {
        "relative_units": nodes,
        "enter_ns": first,
        "leave_ns": last,
        "possible_integer_ms": milliseconds,
        "witness_ms": mid,
        "witness": test,
        "coordinate_half_bin_fraction_left": margin,
        "planar_separations_mas": spans,
        "closest_ns": mins,
        "at_minimum": display(nodes, closest),
        "minimum_minus_last_ns": mins[0] - last[1],
        "stress": audit_range(nodes),
        "spherical_controls": [
            position(raw, table, fits, tag, F(t))["spherical"] for t in (-1, 0, 1)
        ],
    }


def solve():
    c.check(
        c.sha(HOME / "time-plan.md") == PIN and c.sha(c.OUT) == DIRECT, "prior changed"
    )
    table, fits = c.pinned()
    raw = json.loads(c.RAW.read_bytes())
    c.check(
        c.sha(c.RAW) == json.loads(c.OUT.read_bytes())["raw_sha256"], "different angles"
    )
    return {
        "schema": "paired-instant-1",
        "registration": REG,
        "plan": PIN,
        "parent": DIRECT,
        "event": 111934,
        "t0": "2026-12-30T15:57:13Z",
        "action": "ABSTAIN",
        "path_correction": False,
        "time_correction": False,
        "measured": False,
        "sites": 0,
        "exclusions": [],
        "units_per_mas": U,
        "stress_units_per_axis": EPS,
        "stars": {k: characterize(raw, table, fits, k) for k in LABELS},
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--record", action="store_true")
    args = cli.parse_args()
    result = solve()
    data = c.encode(result)
    if args.record:
        with RESULT.open("xb") as file:
            file.write(data)
    c.check(data == RESULT.read_bytes(), "changed evaluation")
    for fit, item in result["stars"].items():
        print(fit, item["possible_integer_ms"], item["closest_ns"], item["at_minimum"])
    print("Relative to printed second only. No clock change. ABSTAIN.")
