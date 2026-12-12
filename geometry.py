"""Local linear Bessel plane from GaiaMoons displayed precision. Reconnaissance only."""

import csv
import datetime as dt
import json
from math import asin, cos, degrees, radians, sin, sqrt
from pathlib import Path

base = Path(__file__).resolve().parent
event = json.loads((base / "event.json").read_text())
epoch = dt.datetime.fromisoformat(event["ca_utc"])
days = (
    epoch - dt.datetime(2000, 1, 1, 12, tzinfo=dt.timezone.utc)
).total_seconds() / 86400


def sex(a):
    return a[0] + a[1] / 60 + a[2] / 3600


ra = 15 * sex(event["apparent_hms"])
dec = radians(sex(event["apparent_dms"]))
pa = radians(event["pa_deg"])
impact = 149597870.7 * event["distance_au"] * radians(event["ca_arcsec"] / 3600)  # km
v = event["speed_kms"]


def plane(lat, lon, t, h=0):
    # deg N, deg E, s from CA, m above ellipsoid. GMST with UTC for UT1.
    p = radians(lat)
    H = radians((280.46061837 + 360.98564736629 * (days + t / 86400) + lon - ra) % 360)
    e2 = 0.00669437999014
    n = 6378.137 / sqrt(1 - e2 * sin(p) ** 2)
    r = (n + h / 1000) * cos(p)
    z = (n * (1 - e2) + h / 1000) * sin(p)
    east = r * sin(H)
    north = z * cos(dec) - r * sin(dec) * cos(H)
    alt = degrees(asin(sin(p) * sin(dec) + cos(p) * cos(dec) * cos(H)))
    return (
        east * cos(pa) - north * sin(pa) - v * t,
        east * sin(pa) + north * cos(pa) - impact,
        alt,
    )


def local(lat, lon, h=0):
    t = 0
    for _ in range(9):
        t += plane(lat, lon, t, h)[0] / v
    x, y, alt = plane(lat, lon, t, h)
    if abs(x) > 1e-5:
        raise ValueError("iteration")
    return t, y, alt


def solve(lon, y):
    lo, hi = 44, 56
    for _ in range(42):
        m = (lo + hi) / 2
        if local(m, lon)[1] < y:
            lo = m
        else:
            hi = m
    t, z, alt = local(m, lon)
    if abs(z - y) > 1e-6:
        raise ValueError("out of map")
    return round(m, 5), round(t, 2), round(alt, 2)


def generate(ys):
    with open(base / "sites.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(
            "ID offset_km lat_N lon_E nominal_UTC seconds_CA star_alt_deg status".split()
        )
        for y in ys:
            for col, lon in [("A", 8.0), ("B", 8.25)]:
                lat, t, alt = solve(lon, y)
                w.writerow(
                    [
                        f"{col}{y:+d}",
                        y,
                        lat,
                        lon,
                        (epoch + dt.timedelta(seconds=t)).strftime("%H:%M:%S.%f")[:-5],
                        t,
                        alt,
                        "SIMULATED",
                    ]
                )


if __name__ == "__main__":
    print(impact, solve(8, 0), solve(8.25, 0))
