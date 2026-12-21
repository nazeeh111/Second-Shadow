"""Select one UTC interval on a 15-second grid for the separate 23 December chart."""

import argparse
import hashlib
import json
from datetime import datetime, timedelta
from fractions import Fraction as F
from itertools import product
from math import ceil, floor
from pathlib import Path

from field import crossing as x
from regional import bounds as b

from . import followup, visibility

HERE = Path(__file__).resolve().parent
PLAN = "39dddff49169fd8ab79700957a5cce4e724fb06abfe726ab10ea5562b84fb840"
OUT = HERE / "north.json"
GRID = 15
BEFORE = 130
AFTER = 131
LAT = (43, 45)
LON = (-105, -95)
HEIGHT = (-100, 2500)
LAG = (F("-0.8"), F(0))
UNIT = 1000000
PRINTED = datetime.fromisoformat("2026-12-23T07:15:29.8Z")
ORIGIN = PRINTED.replace(hour=0, minute=0, second=0, microsecond=0)
MIDNIGHT = F((PRINTED - ORIGIN) // timedelta(microseconds=1), UNIT)
DAY = F((PRINTED - b.EPOCH) // timedelta(microseconds=1), UNIT * 86400)
RA = 15 * (6 + F(38, 60) + F("36.5928") / 3600)
DEC = 21 + F(30, 60) + F("9.398") / 3600
SPEED = F("14.71")
PA = F("1.10")
BASE = (F("280.46061837") + b.RATE * DAY - RA) % 360


def inputs():
    record, _ = followup.references()
    b.verify_chart()
    b.need(
        hashlib.sha256((HERE / "north-plan.md").read_bytes()).hexdigest() == PLAN,
        "clock contract",
    )
    b.need(
        record["apparent"] == "06 38 36.5928 +21 30 09.398"
        and F(record["velocity_kms"]) == -SPEED
        and F(record["pa_deg"]) == PA
        and datetime.fromisoformat(record["printed"]) == PRINTED
        and F(
            (datetime.fromisoformat(record["table"]) - PRINTED)
            // timedelta(microseconds=1),
            UNIT,
        )
        == LAG[0],
        "different chart",
    )
    b.need(
        (6404 - F(HEIGHT[1], 1000)) ** 2 * (1 - b.E2) > b.R**2
        and 6404 * x.RATE * b.PI[1] / 180 < F("0.47") < SPEED
        and 6404 / SPEED - LAG[0] < 450,
        "speed or radius",
    )


def ellipsoid(lat, h):
    sp = b.sin_range(*lat)
    n = x.normal(sp[0])[0], x.normal(sp[1])[1]
    heights = tuple(F(v, 1000) for v in h)
    rho = x.product(b.plus(n, heights), b.cos_range(*lat))
    z = x.product(b.plus(x.product(n, (1 - b.E2,) * 2), heights), sp)
    return rho, z


def enclosure(lat=LAT, lon=LON, height=HEIGHT, epoch=LAG):
    for (lo, hi), (low, high) in zip(
        (lat, lon, height, epoch), (LAT, LON, HEIGHT, LAG), strict=True
    ):
        b.need(low <= lo <= hi <= high, "outside clock domain")
    rho, z = ellipsoid(lat, height)
    sd, cd = b.sine(DEC), b.sine(90 - DEC)
    sp, cp = b.sine(PA), b.sine(90 - PA)
    # UTC relative to the printed epoch. In particular, shift the body's
    # along-track origin when the epoch changes, not the observer's longitude.
    history = [(-450 * UNIT, 450 * UNIT)]
    for _ in range(14):
        lo, hi = history[-1]
        h0 = BASE + lon[0] + x.RATE * F(lo, UNIT)
        h1 = BASE + lon[1] + x.RATE * F(hi, UNIT)
        east = x.product(rho, x.sine(h0, h1))
        north = b.negative(
            x.product(z, cd), x.product(rho, sd, x.sine(h0 + 90, h1 + 90))
        )
        a, c = b.negative(x.product(north, sp), x.product(east, cp))
        a = max(lo, floor(UNIT * (epoch[0] + a / SPEED)))
        c = min(hi, ceil(UNIT * (epoch[1] + c / SPEED)))
        b.need(a <= c, "root lost")
        if (a, c) == history[-1]:
            break
        history.append((a, c))
    return history


def stamp(seconds):
    return (ORIGIN + timedelta(seconds=seconds)).strftime("%H:%M:%S")


def grid(interval):
    lo, hi = (MIDNIGHT + F(t, UNIT) for t in interval)
    return floor((lo - BEFORE) / GRID) * GRID, ceil((hi + AFTER) / GRID) * GRID


def prove():
    inputs()
    box = enclosure()
    a, z = grid(box[-1])
    # Each witness is a fixed site and epoch. Its entire interval excludes
    # the more economical endpoint. Neither witness has to be extremal.
    examples = {}
    for site in product(LAT, LON, HEIGHT, LAG):
        left, right = enclosure(*[(v, v) for v in site])[-1]
        test = {
            "point": [int(v) for v in site[:3]],
            "shift_us": int(site[3] * UNIT),
            "crossing_us": [left, right],
        }
        if MIDNIGHT + F(right, UNIT) - BEFORE < a + GRID:
            examples.setdefault("start", test)
        if MIDNIGHT + F(left, UNIT) + AFTER > z - GRID:
            examples.setdefault("end", test)
    b.need(len(examples) == 2, "clock minimum unresolved")
    mid = visibility.latitude(visibility.elements()["gm23"], -100)
    centre = grid(enclosure((F(str(mid)),) * 2, (-100, -100), (0, 0), (0, 0))[-1])
    start = F(a) - MIDNIGHT
    end = F(z) - MIDNIGHT
    lo, hi = [F(v, UNIT) for v in box[-1]]
    b.need(start + BEFORE <= lo <= hi <= end - AFTER, "clock padding")
    return {
        "forecast": "Separate printed 23 December geometry only",
        "event": 111927,
        "printed": PRINTED.isoformat(),
        "plan": PLAN,
        "model": "WGS84 rotating observer, UTC for UT1, linear JPL79 chart",
        "coordinates": {
            "latitude_N": LAT,
            "longitude_E": LON,
            "height_m": HEIGHT,
            "epoch_shift_us": [-800000, 0],
        },
        "iterations_us": box,
        "utc": [stamp(a), stamp(z)],
        "duration_s": z - a,
        "reserve_us_beyond_120s_121s": [
            int(UNIT * (lo - start - 120)),
            int(UNIT * (end - hi - 121)),
        ],
        "witnesses": examples,
        "central_only": [stamp(v) for v in centre],
        "grid_s": GRID,
        "approved_sites": 0,
        "status": "ABSTAIN",
        "field_credit": False,
    }


def formatted():
    return (json.dumps(prove(), sort_keys=True, indent=2) + "\n").encode()


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--record", action="store_true")
    args = cli.parse_args()
    raw = formatted()
    if args.record:
        with OUT.open("xb") as out:
            out.write(raw)
    else:
        b.need(raw == OUT.read_bytes(), "changed regional clock")
    print(raw.decode(), end="")
