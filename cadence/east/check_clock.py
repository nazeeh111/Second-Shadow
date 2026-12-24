"""Exact bounds for the two extremal crossings. No project or optimizer imports."""

import hashlib
import json
from datetime import datetime, timedelta
from fractions import Fraction as R
from functools import cache
from math import ceil, factorial, floor, isqrt
from pathlib import Path

BASE = Path(__file__).resolve().parent
PLAN = "c0a65d288f2937d62624ce0a8b797b01c72c6b51f3c5614a5e7d29a17d318c7d"
PIN = "21a46b1853363e74eae83eedfecfbd049f213c2475260f3a71695cb52aa7e739"
ZERO = datetime.fromisoformat("2026-12-30T15:57:13Z")
MICRO = 10**6
DAY = 86400
V = R("14.95")
E2 = R("0.00669437999014")
R0 = R("6378.137")
DECL = R(21) + R(31, 60) + R(52948, 3600000)
RIGHT = R(15) * (6 + R(31, 60) + R(300125, 36000000))
ANGLE = R("1.08")
RATE = R("360.98564736629")
Q = 10**17


def need(test, why):
    if not test:
        raise ValueError("Clock check failed: " + why)


def interval(v):
    return (v, v)


def neg(a):
    return -a[1], -a[0]


def add(*terms):
    return sum(x for x, _ in terms), sum(y for _, y in terms)


def multiply(*terms):
    a = b = R(1)
    for x, y in terms:
        p = [a * x, a * y, b * x, b * y]
        a, b = min(p), max(p)
    return a, b


@cache
def pi():
    def arctan(q):
        terms = [R((-1) ** j, (2 * j + 1) * q ** (2 * j + 1)) for j in range(42)]
        return sum(terms), sum(terms[:-1])

    # atan(1/2) + atan(1/3) = pi/4. Alternating terms bound both.
    return multiply(interval(4), add(arctan(2), arctan(3)))


@cache
def trig(degrees, sin):
    """Alternating Maclaurin bounds with rational rounding."""
    need(abs(degrees) <= 30, "angle limit")
    if degrees < 0:
        result = trig(-degrees, sin)
        return neg(result) if sin else result
    if degrees == 0:
        return interval(int(not sin))
    a, b = multiply(pi(), interval(R(degrees, 180)))
    a, b = R(floor(a * Q), Q), R(ceil(b * Q), Q)

    def part(x, n):
        return sum(
            (-1) ** j * x ** (2 * j + sin) / factorial(2 * j + sin) for j in range(n)
        )

    # The smaller argument bounds sin below and cos above.
    small, big = (a, b) if sin else (b, a)
    return R(floor(Q * part(small, 10)), Q), R(ceil(Q * part(big, 11)), Q)


def sn(d):
    return trig(d, True)


def cs(d):
    return trig(d, False)


def hour(t, lon):
    start = datetime.fromisoformat("2000-01-01T12:00:00Z")
    turn = (ZERO - start) // timedelta(seconds=1)
    angle = R("280.46061837") + RATE * (R(turn) + t) / DAY - RIGHT + lon
    return (angle + 180) % 360 - 180


def normal(lat):
    lo, hi = sn(lat)
    bounds = [isqrt(floor(R0**2 * Q**2 / (1 - E2 * s * s))) for s in [lo, hi]]
    return R(bounds[0], Q), R(bounds[1] + 1, Q)


def components(h):
    return add(
        multiply(sn(h), cs(ANGLE)), multiply(cs(h), sn(DECL), sn(ANGLE))
    ), multiply(cs(DECL), sn(ANGLE))


def position(t, lat, lon, height, shift):
    a, c = components(hour(t, lon))
    n = normal(lat)
    hm = interval(R(height, 1000))
    x = multiply(add(n, hm), cs(lat), a)
    y = multiply(add(multiply(n, interval(1 - E2)), hm), sn(lat), c)
    return add(x, neg(y), interval(V * (t - shift)))


def critical(early):
    return (23, 122 if early else 112, 4000, R(-1 if early else 1, 2))


def monotone():
    need(
        R0**2 < 6400**2 * (1 - E2)
        and 6404 * RATE * pi()[1] / (180 * DAY) < R(".47") < V,
        "only one root",
    )
    need(R0 * (1 - E2) > 1, "positive meridional radius plus height")
    # Entire clock support. For A = sin H cos p + cos H sin d sin p,
    # dA/dH must be positive. Use a wider symmetric angle domain.
    first = hour(-451, 112)
    last = hour(451, 122)
    need(
        -12 < first < last < 12 and last - first == 10 + 902 * RATE / DAY, "hour branch"
    )
    need(
        cs(12)[0] * cs(ANGLE)[0] > sn(12)[1] * sn(DECL)[1] * sn(ANGLE)[1],
        "longitude derivative",
    )


def extreme(t, early, with_shift=True):
    # Longitude monotonicity first. At that meridian the latitude
    # derivative is -(M+h)(sin(lat) A + cos(lat) C). The height derivative
    # is cos(lat) A - sin(lat) C. M is the meridional radius of curvature.
    lat, lon, height, shift = critical(early)
    need(-450 <= t <= 450, "time domain")
    a, c = components(hour(t, lon))
    s = (sn(23)[0], sn(25)[1])
    b = (cs(25)[0], cs(23)[1])
    north = neg(add(multiply(s, a), multiply(b, c)))
    up = add(multiply(b, a), neg(multiply(s, c)))
    if early:
        need(north[1] < 0 < up[0], "early extremum")
    else:
        need(up[1] < 0 < north[0], "late extremum")
    return position(t, lat, lon, height, shift if with_shift else R(0))


def point_bracket(record, early):
    case = record["witnesses"]["start" if early else "end"]
    lat, lon, h, shift = critical(early)
    need(
        case["point"] == [lat, lon, h] and case["epoch_us"] == shift * MICRO,
        "wrong example",
    )
    lo, hi = case["bounds_us"]
    need(type(lo) is int and type(hi) is int and hi - lo == 1, "microsecond bracket")
    need(
        extreme(R(lo, MICRO), early)[1] < 0 < extreme(R(hi, MICRO), early)[0],
        "bad root",
    )
    return lo, hi


def ticks(x):
    return floor(MICRO * x[0]), ceil(MICRO * x[1])


def verify(record):
    need(
        record["coordinates"]
        == {
            "latitude_N": [23, 25],
            "longitude_E": [112, 122],
            "height_m": [-100, 4000],
            "epoch_shift_us": [-500000, 500000],
        }
        and record["plan"] == PLAN
        and record["event"] == 111934
        and record["star"] == "3376075917951396096"
        and record["reference"] == ZERO.isoformat()
        and record["minimum_margin_s"] == [130, 131]
        and record["grid_s"] == 15
        and record["field_credit"] is False
        and record["confirmed_sites"] == 0
        and record["status"] == "ABSTAIN",
        "scope",
    )
    monotone()
    start, stop = [
        datetime.fromisoformat("2026-12-30T" + v + "Z") for v in record["utc"]
    ]
    need(
        start < stop
        and stop - start == timedelta(seconds=record["duration_s"])
        and all(t.second % 15 == 0 and not t.microsecond for t in [start, stop]),
        "grid",
    )
    x = (start - ZERO) // timedelta(seconds=1) + 130
    y = (stop - ZERO) // timedelta(seconds=1) - 131
    p = point_bracket(record, True)
    q = point_bracket(record, False)
    need(x * MICRO <= p[0] and q[1] <= y * MICRO, "insufficient margins")
    need(p[1] < (x + 15) * MICRO and (y - 15) * MICRO < q[0], "grid can be shorter")
    a, b = record["range_us"]
    need(
        x * MICRO <= a <= p[0] < q[1] <= b <= y * MICRO
        and record["extra_us"] == [a - x * MICRO, y * MICRO - b],
        "unsupported range",
    )
    left, right = record["fixed_endpoints_mm"]
    need(
        extreme(x, True)[1] * MICRO <= left < 0 < right <= extreme(y, False)[0] * MICRO,
        "signed guards",
    )
    # Additional sensitivity only. The first violation at each time
    # occurs at the same latitude, meridian and height. Solve X=0 in shift.
    r1 = multiply(interval(1 / V), neg(extreme(x, True, False)))
    r2 = multiply(interval(1 / V), extreme(y, False, False))
    return {
        "early_us": p,
        "late_us": q,
        "left_limit_us": ticks(r1),
        "right_limit_us": ticks(r2),
        "common_symmetric_epoch_limit_us": ticks(tuple(map(min, r1, r2))),
    }


def run():
    for name, digest in [
        ("plan.md", PLAN),
        ("clock.json", PIN),
        (
            "chart.json",
            "bbcdc4dac6bf14a0f412de4913968bd55648933e99366129df1735c414cbad45",
        ),
        (
            "../targets.json",
            "6a0e6501ddd0e86906a9cf4f4c826b6ffeb6d3a2c764458e98eb4fd4ac89944b",
        ),
        (
            "../chart.json",
            "8a037f9c76c148fbcd955e5390f482357026ee99794141a0a330ea3d5fd1e6e3",
        ),
    ]:
        need(
            hashlib.sha256((BASE / name).read_bytes()).hexdigest() == digest,
            "changed " + name,
        )
    return verify(json.loads((BASE / "clock.json").read_bytes()))


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
    print("Two extremal crossings. Shortest regional clock verified. ABSTAIN.")
