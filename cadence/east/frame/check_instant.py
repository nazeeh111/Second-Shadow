"""Independent Decimal reader for the apparent angle and minimum-time test.

No imports from the project. Angle roots are bracketed by crossing signs,
and minima by normality and endpoint comparisons on the two closed segments.
"""

import hashlib
import json
import math
from decimal import Decimal as D
from decimal import localcontext
from pathlib import Path

HERE = Path(__file__).resolve().parent
REG = "7d0f4be1abee2cd11a09ab4dc95b9fb75c67f050"
PIN = "3253e21f5cac811081c6314f7f517618dcab1e1c8e28bacc6dc7d27d99e5c2f1"
INPUTS = {
    "time-plan.md": PIN,
    "comparison.json": "b9ce2475421f359ac5bafcd6a45d758e666ff91698ebc8b5fc925ae406a93dab",
    "vectors.json": "73fe7d6f751964db1226cd721d548bb5b6c58ddef3441b81882e8619ac3cb468",
    "../direct-rays.json": "a32799c53d6225951462e0d98b657e8c1cdf538581991a985616656dc01b499b",
}
N = 10**9
U = 10**6
TAGS = {"dr3", "dr4_association"}


def need(x, why):
    if not x:
        raise ValueError(why)


def close(x, y, error):
    need(abs(float(x) - float(y)) < error, "reported coordinate or angle")


def sincos(x):
    # All arguments below 0.38 rad. Taylor terms through degree 33.
    s, c, t = D(0), D(0), D(1)
    for n in range(34):
        if n % 2:
            s += t
        else:
            c += t
        t *= x / (n + 1)
        if n % 2:
            t = -t
    return s, c


def radian():
    # Machin's identity. At 42 terms the next arctangent term is below 1e-60.
    def arc(q):
        return sum(D(-1) ** k / (D(q) ** (2 * k + 1) * (2 * k + 1)) for k in range(42))

    return 16 * arc(5) - 4 * arc(239)


def sky(direction):
    a, d = map(float, direction)
    return math.cos(a) * math.cos(d), math.sin(a) * math.cos(d), math.sin(d)


def on_sphere(s, p):
    x, y, z = sky(s)
    a, b, c = sky(p)
    v = math.hypot(x, y)
    east = (x * b - y * a) / v
    north = c * v - (a * x + b * y) * z / v
    return (
        math.degrees(math.atan2(math.hypot(east, north), x * a + y * b + z * c))
        * 3600000,
        math.degrees(math.atan2(east, north)),
    )


def test_pair(t, tag, rays, obs, result):
    selection = 0 if t < 0 else 2

    def interpolate(samples):
        return [
            a + (b - a) * abs(t)
            for a, b in zip(samples[1], samples[selection], strict=True)
        ]

    s, p = (interpolate([q[label] for q in rays]) for label in (tag, "jpl"))
    separation, angle = on_sphere(s, p)
    body = interpolate([[D(u) for u in row[1:3]] for row in obs])
    a0 = D(6 * 3600 + 29 * 60) + D("50.6177")
    d0 = D(21 * 3600 + 33 * 60) + D("0.170")
    am = D(6 * 3600 + 31 * 60) + D("30.0127")
    dm = D(21 * 3600 + 31 * 60) + D("53.100")

    def of_date(ray, a, d):
        return [
            (ray[0] * 43200 / radian() - a) * 10**6,
            (ray[1] * 648000 / radian() - d) * 1000,
        ]

    estimated = {
        "object_date": of_date(p, am, dm),
        "star_date": of_date(s, am - D(".0002"), dm - D(".152")),
        "object_icrf": [(body[0] * 240 - a0) * 10**6, (body[1] * 3600 - d0) * 1000],
    }
    reserve = []
    for name, pair in estimated.items():
        for i, half in enumerate((50, D(".5"))):
            reserve.append(1 - abs(pair[i]) / half)
            if result:
                close(result["residuals_us_mas"][name][i], pair[i], 0.00008)
    if result:
        close(result["spherical"][0], separation, 0.00001)
        close(result["spherical"][1], angle, 0.00001)
        need(151.5 < separation < 152.5 and 1.075 < angle < 1.085, "witness")
        need(
            all(
                result[k] is True
                for k in ("all_eight_inside", "angle_inside", "separation_inside")
            ),
            "flags",
        )
    return min(reserve)


def analyze(tag, row, raw, table, fit):
    pi = radian()
    cos = sincos(D("21.53137444444444444444444444444444444444") * pi / 180)[1]
    # Canonical raw angles are exact displayed decimal radians here.
    dirs = [
        {
            label: x["iau2006"]
            for label, x in raw["samples"][str(i)]["directions"].items()
        }
        for i in (-1, 0, 1)
    ]
    knots = []
    for i, v in enumerate(dirs):
        for got, expected in zip(
            row["spherical_controls"][i], on_sphere(v[tag], v["jpl"]), strict=True
        ):
            close(got, expected, 1e-5)
        pair = []
        for j, factor in enumerate((cos, D(1))):
            nominal = (v["jpl"][j] - v[tag][j]) * factor * 648000000 * U / pi
            got = row["relative_units"][i][j]
            # Stored float subtractions and decimal re-reading can straddle a half tick.
            need(type(got) is int and abs(nominal - got) < D(".60"), "angular knot")
            pair.append(D(got))
        knots.append(pair)

    def point(t):
        far = knots[0 if t < 0 else 2]
        return [
            x * (1 - abs(t)) + abs(t) * y for x, y in zip(knots[1], far, strict=True)
        ]

    def cross(t, p):
        sn, cs = sincos(D(p) * pi / 180000)
        east, north = point(t)
        return east * cs - north * sn

    def distance2(t):
        return sum(x * x for x in point(t))

    for key, val in [("enter_ns", 1085), ("leave_ns", 1075)]:
        a, b = row[key]
        need(b == a + 1 and -N // 2 <= a < b <= 0, "root enclosure")
        # The margin here is much larger than the term remainder.
        need(
            cross(D(a) / N, val) > D("1e-20") and cross(D(b) / N, val) < D("-1e-20"),
            "root signs",
        )
    lo = D(row["enter_ns"][0]) / N
    hi = D(row["leave_ns"][1]) / N
    need(lo < hi < 0, "order")
    hits = [
        i
        for i in range(-500, 501)
        if cross(D(i) / 1000, 1085) < 0 < cross(D(i) / 1000, 1075)
    ]
    need(hits == row["possible_integer_ms"] and row["witness_ms"] in hits, "integer ms")
    selected = D(row["witness_ms"]) / 1000
    need(abs(2 * selected - lo - hi) < D(".001"), "middle integer")
    bound = test_pair(selected, tag, dirs, table, row["witness"])
    fixed = fit["untranslated"][tag]["residuals_us_mas"]["star_icrf"]
    need(fixed == row["witness"]["residuals_us_mas"]["star_icrf"], "astrometric star")
    stable = min(1 - abs(x) / h for x, h in zip(fixed, (D(50), D(".5")), strict=True))
    close(row["witness"]["smallest_fraction_left"], min(bound, stable), 0.00002)
    ends = [test_pair(t, tag, dirs, table, None) for t in (lo, hi)]
    need(min(ends + [stable]) > D(".20"), "coordinate window")
    close(row["coordinate_half_bin_fraction_left"], min(*ends, stable), 0.00002)
    for t, reported in zip((lo, hi), row["planar_separations_mas"], strict=True):
        close(reported, distance2(t).sqrt() / U, 1e-6)
        need((D("151.5") * U) ** 2 < distance2(t) < (D("152.5") * U) ** 2, "separation")

    # A positive second difference on either line, continuity and these
    # one-sided derivative signs identify the minimum on both pieces.
    def slope(t, sign):
        x, y = point(t)
        dx, dy = [
            sign * (b - a) for a, b in zip(knots[1], knots[1 + sign], strict=True)
        ]
        return dx * x + dy * y

    m, n = row["closest_ns"]
    u, v = D(m) / N, D(n) / N
    need(
        n == m + 1
        and 0 < u < v < D(".5")
        and slope(0, -1) < 0
        and slope(u, 1) < 0 < slope(v, 1),
        "wrong minimum",
    )
    need(
        row["minimum_minus_last_ns"] == m - row["leave_ns"][1]
        and m - row["leave_ns"][1] > 50_000_000,
        "time difference",
    )
    center = (u + v) / 2
    x, y = point(center)
    close(row["at_minimum"][0], distance2(center).sqrt() / U, 1e-6)
    close(row["at_minimum"][1], math.degrees(math.atan2(x, y)), 1e-7)
    # Actual nominal motions are increasing in y, decreasing in x.
    sn, cs = sincos(D("1.075") * pi / 180)
    delta = D(4000)
    upper = row["stress"]["derivative_upper_units_s"]
    need(
        type(upper) is list and len(upper) == 2 and all(type(v) is int for v in upper),
        "both velocity segments",
    )
    for i, reported in enumerate(upper):
        vx, vy = [b - a for a, b in zip(knots[i], knots[i + 1], strict=True)]
        need(vx + 2 * delta < 0 and vy - 2 * delta > 0, "direction")
        worst = (vx + 2 * delta) * sn / cs + vy + 2 * delta
        need(
            reported - 1 < worst <= reported < -22600
            and min(k[1] for k in knots) > delta,
            "inbound test",
        )
    # Test every corner of the four independently perturbed left-segment coordinates.
    shift = row["stress"]["crossing_error_ns"]
    need(type(shift) is int and 0 < shift <= 433000, "stress time")
    need(
        -100_000_000 < row["enter_ns"][0] - shift and row["leave_ns"][1] + shift < 0,
        "UTC tenth lies inside the stress envelope",
    )
    for value in (1075, 1085):
        s, c = sincos(value * pi / 180000)

        def intercept(d, s=s, c=c):
            a, b = [
                (x + dx) * c - (y + dy) * s
                for (x, y), (dx, dy) in zip(knots[:2], d, strict=True)
            ]
            need(a > 0 > b, "crossing domain")
            return N * b / (a - b)

        zero = intercept([(0, 0), (0, 0)])
        for k in range(16):
            z = [delta if k & (1 << j) else -delta for j in range(4)]
            need(abs(intercept([z[:2], z[2:]]) - zero) < shift, "perturbed crossing")


def read():
    for file, digest in INPUTS.items():
        need(
            hashlib.sha256((HERE / file).read_bytes()).hexdigest() == digest,
            "changed input " + file,
        )
    return [
        json.loads((HERE / file).read_bytes(), parse_float=D)
        for file in (
            "instants.json",
            "vectors.json",
            "../direct-rays.json",
            "comparison.json",
        )
    ]


def verify(doc, raw, obs, prior):
    need(
        doc["schema"] == "paired-instant-1"
        and doc["registration"] == REG
        and doc["plan"] == PIN
        and doc["parent"] == INPUTS["comparison.json"]
        and doc["event"] == 111934
        and doc["t0"] == "2026-12-30T15:57:13Z"
        and doc["action"] == "ABSTAIN"
        and doc["sites"] == 0
        and doc["exclusions"] == []
        and all(
            doc[k] is False for k in ("time_correction", "path_correction", "measured")
        )
        and doc["units_per_mas"] == U
        and doc["stress_units_per_axis"] == 4000,
        "policy",
    )
    need(doc["stars"].keys() == TAGS, "wrong star alternatives")
    with localcontext() as ctx:
        ctx.prec = 52
        for tag, row in doc["stars"].items():
            analyze(tag, row, raw, obs["samples"], prior["systems"]["iau2006"])


if __name__ == "__main__":
    verify(*read())
    print(
        "Two nominal fits, 2,002 integer clock offsets and 64 perturbed crossings checked. ABSTAIN."
    )
