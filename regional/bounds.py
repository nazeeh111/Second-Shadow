"""A conservative clock envelope for a public US coordinate box.

The scope is the original, linear, printed JPL79 chart. No new ephemeris,
posterior, phase position or observer data enter this secondary calculation.
"""

import hashlib
import json
from datetime import datetime, timedelta
from fractions import Fraction as F
from functools import lru_cache
from math import ceil, factorial, floor, isqrt
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
D = 10**11
DEGREES = 180
PI = (F(3141592653589793238, 10**18), F(3141592653589793239, 10**18))
CA = datetime.fromisoformat("2026-12-21T00:38:16.2+00:00")
EPOCH = datetime.fromisoformat("2000-01-01T12:00:00+00:00")
START = datetime.fromisoformat("2026-12-21T00:41:30+00:00")
STOP = datetime.fromisoformat("2026-12-21T00:46:45+00:00")
BOX = {"latitude_N": [33, 40], "longitude_E": [-85, -75], "height_m": [-100, 2100]}
PHI = BOX["latitude_N"]
LON = BOX["longitude_E"]
H = BOX["height_m"]
RATE = F("360.98564736629")
R = F("6378.137")
E2 = F("0.00669437999014")
SPEED = F("14.50")
PA = F("1.10")
RA = 15 * (6 + F(40, 60) + F("45.5151") / 3600)
DEC = 21 + F(29, 60) + F("34.824") / 3600
SHIFT = (
    F("280.46061837")
    + RATE * F((CA - EPOCH) // timedelta(microseconds=1), 86400 * 10**6)
    - RA
    - 360 * 9878
)


def need(ok, what):
    if not ok:
        raise ValueError(what)


def clock(s):
    return (CA + timedelta(seconds=s)).strftime("%H:%M:%S")


def verify_chart():
    payload = (ROOT / "event.json").read_bytes()
    need(
        hashlib.sha256(payload).hexdigest()
        == "fd7804339fecfd84d7583732124e0ce65617ef8a86bc834614fc96e5d7ac27a8",
        "chart changed",
    )
    event = json.loads(payload, parse_float=F)
    need(
        event["ephemeris"] == "JPL79"
        and datetime.fromisoformat(event["ca_utc"]) == CA
        and event["speed_kms"] == -SPEED
        and event["pa_deg"] == PA
        and event["apparent_hms"] == [6, 40, F("45.5151")]
        and event["apparent_dms"] == [21, 29, F("34.824")],
        "timing constants",
    )

    # The Machin identity and alternating arctangent series give strict rational endpoints.
    def atan(n):
        terms = [F((-1) ** k, (2 * k + 1) * n ** (2 * k + 1)) for k in range(20)]
        return sum(terms), sum(terms[:-1])

    x, y = atan(5), atan(239)
    need(PI[0] < 16 * x[0] - 4 * y[1] < 16 * x[1] - 4 * y[0] < PI[1], "pi enclosure")


@lru_cache(None)
def sine(a):
    """Outward sine enclosure for a nonnegative acute angle given in degrees."""
    a = F(a)
    need(0 <= a <= 90, "sine domain")
    z = a * PI[0] / DEGREES
    # The sine Taylor series alternates with decreasing magnitudes here.
    parts = [F((-1) ** j, factorial(2 * j + 1)) * z ** (2 * j + 1) for j in range(10)]
    # Add a Lipschitz allowance for using the lower endpoint of pi.
    err = a * (PI[1] - PI[0]) / DEGREES
    lo = floor((sum(parts) - err) * D)
    hi = ceil((sum(parts[:-1]) + err) * D)
    return F(max(0, lo), D), F(min(D, hi), D)


def sin_range(a, b):
    need(0 <= a <= b <= 90, "first quadrant")
    return sine(a)[0], sine(b)[1]


def cos_range(a, b):
    return sin_range(90 - b, 90 - a)


def mul(*args):
    a = b = 1
    for x, y in args:
        need(0 <= x <= y, "nonnegative product")
        a *= x
        b *= y
    return a, b


def plus(a, b):
    return a[0] + b[0], a[1] + b[1]


def negative(a, b):
    return a[0] - b[1], a[1] - b[0]


def sight(t):
    # H in [-90,0] throughout. Work in degrees west of the local meridian.
    hour = tuple(
        -(SHIFT + lon + RATE * F(sec, 86400))
        for lon, sec in zip(reversed(LON), reversed(t), strict=True)
    )
    return sin_range(*hour), cos_range(*hour)


def radii():
    def n_bounds(s):
        value = R**2 / (1 - E2 * s**2)
        root = isqrt(floor(value * D**2))
        return F(root, D), F(root + 1, D)

    sp = sin_range(*PHI)
    n = n_bounds(sp[0])[0], n_bounds(sp[1])[1]
    h = tuple(F(a, 1000) for a in H)
    rho = mul(plus(n, h), cos_range(*PHI))
    z = mul(plus(mul(n, (1 - E2, 1 - E2)), h), sp)
    return rho, z


def image(t):
    rho, z = radii()
    sh, ch = sight(t)
    north = negative(mul(z, cos_range(DEC, DEC)), mul(rho, sine(DEC), ch))
    west = mul(rho, sh)
    along = plus(mul(west, cos_range(PA, PA)), mul(north, sine(PA)))
    return tuple(x / SPEED for x in along)


def clock_enclosure():
    verify_chart()
    # For the stated heights the norm is at most 6402 km, independently
    # of hour angle. The projected speed of the site is below 0.47 km/s.
    need((6402 - F(H[1], 1000)) ** 2 * (1 - E2) > R**2 and 450 * SPEED > 6402, "radius")
    need(6402 * RATE * PI[1] / 180 / 86400 < F("0.47") < SPEED, "unique root")
    past = [(-450, 450)]
    for _ in range(8):
        lo, hi = image(past[-1])
        row = (floor(lo * 1000) / F(1000), ceil(hi * 1000) / F(1000))
        need(past[-1][0] <= row[0] <= row[1] <= past[-1][1], "enclosure expansion")
        if row == past[-1]:
            break
        past.append(row)
    first, last = past[-1]
    lower, upper = floor(first), ceil(last)
    start = F((START - CA) // timedelta(microseconds=1), 10**6)
    stop = F((STOP - CA) // timedelta(microseconds=1), 10**6)
    guard = min(lower - start - 120, stop - upper - 121)
    need(guard >= 10 and stop - start == 315, "insufficient time reserve")
    _, ch = sight((start, stop))
    dot = plus(
        mul(sin_range(*PHI), sine(DEC)), mul(cos_range(*PHI), cos_range(DEC, DEC), ch)
    )
    low = max(x for x in range(85) if sine(x)[1] <= dot[0])
    high = min(x for x in range(1, 90) if sine(x)[0] >= dot[1])
    need(high < 30, "changed altitude screen")
    return {
        "model": "printed JPL79, rotating WGS84, linear impact plane, UTC for UT1",
        "event": 396,
        "status": "ABSTAIN",
        "new_prediction": False,
        "approved_sites": 0,
        "region": BOX,
        "offset_enclosures_ms": [[int(lo * 1000), int(hi * 1000)] for lo, hi in past],
        "outer_utc": [clock(lower), clock(upper + 1)],
        "recording_utc": [START.isoformat(), STOP.isoformat()],
        "duration_s": int(stop - start),
        "reserve_s_at_least": floor(guard),
        "star_altitude_bounds_deg": [low, high],
        "passes_30_degree_screen": False,
    }


if __name__ == "__main__":
    print(json.dumps(clock_enclosure(), indent=2, sort_keys=True))
