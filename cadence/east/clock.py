"""Minimize the shared recording interval on a UTC quarter-minute grid."""

import argparse
from datetime import datetime, timedelta
from fractions import Fraction as R
from itertools import product
from math import ceil, floor

from field import crossing as x
from field.catalog import encode, require
from regional import bounds as b

from .. import north, visibility
from . import sources

OUT = sources.HOME / "clock.json"
DAY = datetime.fromisoformat("2026-12-30T00:00:00Z")
REF = DAY + timedelta(hours=15, minutes=57, seconds=13)
T = int((REF - DAY).total_seconds())
MICRO = 10**6
LAT = (23, 25)
LON = (112, 122)
HEIGHT = (-100, 4000)
SHIFT = (R(-1, 2), R(1, 2))
BOX = (LAT, LON, HEIGHT, SHIFT)
PRE, POST, GRID = 130, 131, 15
SPEED = R("14.95")
ANGLE = R("1.08")
RA = 15 * (6 + R(31, 60) + R("30.0125") / 3600)
DEC = 21 + R(31, 60) + R("52.948") / 3600
U = R((REF - b.EPOCH) // timedelta(seconds=1), 86400)
ORIGIN = (R("280.46061837") + U * b.RATE - RA + 180) % 360 - 180
SD, CD = x.point(DEC), x.point(90 + DEC)
SP, CP = x.point(ANGLE), x.point(90 + ANGLE)


def inputs():
    d, _ = sources.inputs()
    require(
        d["apparent"] == "06 31 30.0125 +21 31 52.948"
        and R(d["velocity_kms"]) == -SPEED
        and R(d["pa_deg"]) == ANGLE
        and datetime.fromisoformat(d["printed"]) == REF,
        "clock input",
    )
    require(
        (6405 - 4) ** 2 * (1 - b.E2) > b.R**2
        and 6405 * x.RATE * b.PI[1] / 180 < R(".47") < SPEED
        and R(6405, 1) / SPEED + SHIFT[1] < 450,
        "spin bound",
    )


def enclosure(lat=LAT, lon=LON, h=HEIGHT, shift=SHIFT):
    """t is UTC relative to the printed epoch. Offset only the moving body."""
    for (lo, hi), (a, z) in zip((lat, lon, h, shift), BOX, strict=True):
        require(
            a <= lo <= hi <= z and all(isinstance(v, (int, R)) for v in (lo, hi)),
            "outside UTC domain",
        )
    rho, vertical = north.ellipsoid(lat, h)
    state = [(-450 * MICRO, 450 * MICRO)]
    for _ in range(14):
        left, right = state[-1]
        h0 = ORIGIN + lon[0] + x.RATE * R(left, MICRO)
        h1 = ORIGIN + lon[1] + x.RATE * R(right, MICRO)
        east = x.product(rho, x.sine(h0, h1))
        up = b.negative(
            x.product(vertical, CD), x.product(rho, SD, x.sine(h0 + 90, h1 + 90))
        )
        a, z = b.negative(x.product(up, SP), x.product(east, CP))
        nxt = (
            max(left, floor(MICRO * (shift[0] + a / SPEED))),
            min(right, ceil(MICRO * (shift[1] + z / SPEED))),
        )
        require(nxt[0] <= nxt[1], "empty root interval")
        if nxt == state[-1]:
            break
        state.append(nxt)
    return state


def grid(lo, hi):
    return GRID * floor((T + R(lo, MICRO) - PRE) / GRID), GRID * ceil(
        (T + R(hi, MICRO) + POST) / GRID
    )


def instant(sec):
    return (DAY + timedelta(seconds=sec)).strftime("%H:%M:%S")


def fixed(point):
    return enclosure(*[(v, v) for v in point])[-1]


def at_time(t, lat=LAT, lon=LON, h=HEIGHT, shift=SHIFT):
    """Interval for signed along-track distance at one common UTC, in km."""
    rho, z = north.ellipsoid(lat, h)
    theta = ORIGIN + x.RATE * t
    si = x.sine(theta + lon[0], theta + lon[1])
    co = x.sine(theta + lon[0] + 90, theta + lon[1] + 90)
    # X = rho (sin H cos P + sin D cos H sin P) - z cos D sin P + v(t-shift).
    m = b.plus(x.product(si, CP), x.product(SD, co, SP))
    lhs = b.negative(x.product(rho, m), x.product(z, CD, SP))
    return b.plus(lhs, ((t - shift[1]) * SPEED, (t - shift[0]) * SPEED))


def proof():
    inputs()
    history = enclosure()
    low, high = history[-1]
    # Endpoint witnesses need not be true extremizers.
    examples = {}
    for p in product(*BOX):
        lo, hi = fixed(p)
        for tag, test in (("start", -hi), ("end", lo)):
            if tag not in examples or test > examples[tag][0]:
                examples[tag] = (
                    test,
                    {
                        "point": p[:3],
                        "epoch_us": int(p[3] * MICRO),
                        "bounds_us": [lo, hi],
                    },
                )
    witnesses = {k: v for k, (_, v) in examples.items()}
    need_lo = witnesses["start"]["bounds_us"][1]
    need_hi = witnesses["end"]["bounds_us"][0]
    # For a whole box, a fixed-point iteration treats an early local
    # crossing and a late orientation of Earth as simultaneous. Evaluate
    # X at just the two necessary grid endpoints to avoid that widening.
    start, end = grid(need_lo, need_hi)
    early, late = start + PRE - T, end - POST - T
    for steps in (1, 2, 4, 8, 16, 32, 64):
        width = R(LAT[1] - LAT[0], steps)
        strips = [(LAT[0] + i * width, LAT[0] + (i + 1) * width) for i in range(steps)]
        upper = max(at_time(early, lat)[1] for lat in strips)
        lower = min(at_time(late, lat)[0] for lat in strips)
        if upper < 0 < lower:
            break
    require(upper < 0 < lower, "clock minimum still open")
    # Along-track derivative is positive and below SPEED + 0.47 km/s.
    v = SPEED + R("0.47")
    low = max(low, floor((early - upper / v) * MICRO))
    high = min(high, ceil((late - lower / v) * MICRO))
    require(grid(low, high) == (start, end), "root interval not certified")
    require(low <= need_lo <= need_hi <= high, "inconsistent range")
    centre = visibility.latitude(visibility.elements()["gm30"], 117)
    contrast = grid(*fixed((R(str(centre)), 117, 0, 0)))
    return {
        "event": 111934,
        "star": sources.STAR,
        "plan": sources.PLAN,
        "registered": sources.REV,
        "reference": REF.isoformat(),
        "coordinates": {
            "latitude_N": LAT,
            "longitude_E": LON,
            "height_m": HEIGHT,
            "epoch_shift_us": [-500000, 500000],
        },
        "iterations_us": history,
        "subintervals": steps,
        "fixed_endpoints_mm": [ceil(upper * 10**6), floor(lower * 10**6)],
        "range_us": [low, high],
        "witnesses": witnesses,
        "utc": [instant(start), instant(end)],
        "duration_s": end - start,
        "grid_s": GRID,
        "minimum_margin_s": [PRE, POST],
        "extra_us": [low - (start - T + PRE) * MICRO, (end - T - POST) * MICRO - high],
        "central_zero_only": [instant(v) for v in contrast],
        "status": "ABSTAIN",
        "confirmed_sites": 0,
        "field_credit": False,
    }


def read():
    data = proof()
    require(encode(data) == OUT.read_bytes(), "revised clock")
    return data


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--record", action="store_true")
    opts = cli.parse_args()
    if opts.record:
        raw = encode(proof())
        with OUT.open("xb") as dest:
            dest.write(raw)
    print(encode(read()).decode(), end="")
