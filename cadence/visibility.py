"""A nominal reference-ray and sky-altitude check. No sites or companion positions."""

import argparse
import csv
import json
from dataclasses import dataclass
from datetime import datetime, timedelta
from io import StringIO
from math import asin, atan2, ceil, cos, degrees, floor, radians, sin, sqrt
from pathlib import Path

from . import precision

BASE = Path(__file__).resolve().parent
OUT = BASE / "meridians.csv"
RATE = 0.0043  # conservative degrees/second for the formulas below
MARGIN = 0.1
STEP = 10
GRID = sorted([*range(-180, 180), 8.25])
SKY = ((30, -18), (20, -12))
SAMPLES = (*range(-120, 121, STEP), 121)


@dataclass(frozen=True)
class Track:
    key: str
    epoch: datetime
    ra: float
    dec: float
    star: str
    position: float
    impact: float
    speed: float

    def when(self, t):
        return self.epoch + timedelta(seconds=t)


def elements():
    _, chart, _ = precision.sources()
    meta = json.loads((BASE / "targets.json").read_bytes())
    first = json.loads((BASE.parent / "event.json").read_bytes())
    targets = {
        "gm21": (
            first["ca_utc"],
            first["apparent_hms"] + first["apparent_dms"],
            first["icrf"],
            first["pa_deg"],
            first["ca_arcsec"],
            first["distance_au"],
            first["speed_kms"],
        )
    }
    for date in ("gm23", "gm30"):
        q = chart[date]
        targets[date] = (
            q["printed"],
            list(map(float, q["apparent"].split())),
            meta[date]["astrometric"],
            float(q["pa_deg"]),
            float(q["ca_arcsec"]),
            float(meta[date]["distance_au"]),
            float(meta[date]["velocity_kms"]),
        )
    result = {}
    for date, (utc, coords, star, pa, ca, dist, velocity) in targets.items():
        h, m, s, d, j, k = coords
        result[date] = Track(
            date,
            datetime.fromisoformat(utc),
            radians(15 * (h + m / 60 + s / 3600)),
            radians(d + j / 60 + k / 3600),
            star,
            radians(pa),
            149597870.7 * dist * radians(ca / 3600),
            velocity,
        )
    return result


def days(track, t):
    return (
        (track.epoch - datetime.fromisoformat("2000-01-01T12:00:00Z")).total_seconds()
        + t
    ) / 86400


def solar(day):
    # USNO approximation. Ecliptic latitude zero.
    anomaly = radians(357.529 + 0.98560028 * day)
    lon = radians(
        280.459 + 0.98564736 * day + 1.915 * sin(anomaly) + 0.020 * sin(2 * anomaly)
    )
    e = radians(23.439 - 0.00000036 * day)
    return atan2(cos(e) * sin(lon), cos(lon)), asin(sin(e) * sin(lon))


def lst(day, lon):
    return radians((280.46061837 + 360.98564736629 * day + lon) % 360)


def height(phi, H, dec):
    dot = sin(phi) * sin(dec) + cos(phi) * cos(dec) * cos(H)
    return degrees(asin(min(1, max(-1, dot))))


def intercept(track, latitude, longitude):
    """Intersection with the along-track plane, whether or not it is above ground."""
    phi = radians(latitude)
    e2 = 0.00669437999014
    n = 6378.137 / sqrt(1 - e2 * sin(phi) ** 2)
    r = n * cos(phi)
    z = n * (1 - e2) * sin(phi)
    t = 0
    for _ in range(10):
        H = lst(days(track, t), longitude) - track.ra
        east = r * sin(H)
        north = z * cos(track.dec) - r * cos(H) * sin(track.dec)
        u = east * cos(track.position) - north * sin(track.position)
        v = east * sin(track.position) + north * cos(track.position)
        gap = u - t * track.speed
        t = u / track.speed
    if abs(gap) > 1e-5 or abs(t) > 450:
        raise ValueError("nominal crossing failed")
    return t, v - track.impact


def latitude(track, longitude):
    lo, hi = -80, 80
    if not (
        intercept(track, lo, longitude)[1] < 0 < intercept(track, hi, longitude)[1]
    ):
        raise ValueError("unbracketed reference ray")
    for _ in range(39):
        m = (lo + hi) / 2
        if intercept(track, m, longitude)[1] < 0:
            lo = m
        else:
            hi = m
    return round((lo + hi) / 2, 6)


def elevations(track, lat, lon, t):
    d = days(track, t)
    a, b = solar(d)
    hour = lst(d, lon)
    phi = radians(lat)
    return height(phi, hour - track.ra, track.dec), height(phi, hour - a, b)


def outcome(lo, hi, cut):
    star, sun = cut
    return "pass" if lo >= star + MARGIN and hi <= sun - MARGIN else "withhold"


def row(track, lat, lon, tag="reference", offset=0):
    t, error = intercept(track, lat, lon)
    if abs(error - offset) > 0.001:
        raise ValueError("not the requested crossing")
    at = track.when(t)
    target, sun = zip(
        *(elevations(track, lat, lon, t + d) for d in SAMPLES), strict=True
    )
    erosion = STEP / 2 * RATE
    lo = floor((min(target) - erosion) * 1000) / 1000
    hi = ceil((max(sun) + erosion) * 1000) / 1000
    # For an invisible geometric intersection retain its time as a calculation,
    # with no observational window.
    stamp = at.isoformat(timespec="milliseconds").replace("+00:00", "Z")
    return {
        "event": track.key,
        "kind": tag,
        "lon_E": lon,
        "lat_N": lat,
        "offset_km": offset,
        "geometric_utc": stamp,
        "star_floor_deg": lo,
        "sun_ceiling_deg": hi,
        "dark30": outcome(lo, hi, SKY[0]),
        "twilight20": outcome(lo, hi, SKY[1]),
        "deployment": "NONE",
        "field": "ABSTAIN",
    }


def fixed_times():
    """An extra transport check on the same 56 simulated points."""
    extra = []
    pts = [r for r in read() if r["kind"] != "reference"]
    for date, e in elements().items():
        if date == "gm30":
            continue
        for point in pts:
            lat, lon = map(float, (point["lat_N"], point["lon_E"]))
            t, b = intercept(e, lat, lon)
            # The actual packet window is 00:36:00 through 00:40:01 UTC.
            mid = -16.2 if date == "gm21" else t
            a, h = zip(
                *(elevations(e, lat, lon, mid + x) for x in SAMPLES), strict=True
            )
            extra.append((date, lat, lon, mid, b, min(a), max(h), max(a)))
    if len(extra) != 112:
        raise ValueError("missing simulated points")
    return extra


def table():
    events = elements()
    samples = [
        row(track, latitude(track, lon), lon)
        for track in events.values()
        for lon in GRID
    ]
    with (BASE.parent / "sites.csv").open() as f:
        for s in csv.DictReader(f):
            if s["status"] != "SIMULATED":
                raise ValueError("unexpected observed data")
            samples.append(
                row(
                    events["gm21"],
                    float(s["lat_N"]),
                    float(s["lon_E"]),
                    s["ID"],
                    int(s["offset_km"]),
                )
            )
    if len(samples) != 3 * 361 + 56:
        raise ValueError("missing input")
    return samples


def dump(rows):
    out = StringIO()
    writer = csv.DictWriter(out, list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue().encode()


def read():
    with OUT.open() as f:
        return list(csv.DictReader(f))


def runs(values):
    """Consecutive passing integer meridians without bridging the date line."""
    segments = []
    for m in sorted({v for v in values if type(v) is int}):
        if segments and segments[-1][1] == m - 1:
            segments[-1][1] = m
        else:
            segments.append([m, m])
    return segments


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write", action="store_true")
    args = cli.parse_args()
    rows = table()
    data = dump(rows)
    if args.write:
        with OUT.open("xb") as f:
            f.write(data)
    if data != OUT.read_bytes():
        raise ValueError("changed altitude check")
    for label in elements():
        for mode in ("dark30", "twilight20"):
            passing = [
                r["lon_E"]
                for r in rows
                if r["event"] == label
                and r["kind"] == "reference"
                and r[mode] == "pass"
            ]
            print(
                label,
                mode,
                len(passing),
                "integer runs",
                runs(passing),
                "8.25E",
                8.25 in passing,
            )
    print(len(rows), "geometric traces. Field ABSTAIN.")
