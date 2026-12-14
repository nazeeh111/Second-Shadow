"""Minimize cost by a common-orbit bound on each adjacent pair.

The independent verifier reads the printed coordinates. It does not need this
solver's center estimates or any of its floating point geometry.
"""

import argparse
import csv
import json
from datetime import timedelta
from fractions import Fraction as Q
from hashlib import sha256
from io import StringIO
from math import ceil
from pathlib import Path

from geometry import base, epoch, local

HERE = Path(__file__).resolve().parent
SPEC = "b00e7fd380b1d15e478bde3ff4dd1f7e9f0f327a42ad57e445384fc3d780be90"
BANDS = {
    # y bounds, latest possible absolute local time, crossing shift, transverse speed
    "south": (-91, -85, Q(32), Q("7.2"), Q(".0118")),
    "north": (65, 73, Q("30.6"), Q("8.1"), Q(".0136")),
}
LONGITUDES = {"A": 8.00, "B": 8.25}
COLUMNS = ["ID", "band", "position", "lat_N", "lon_E", "nominal_UTC", "nominal_normal_km", "status"]


def centers(mode):
    """Target equal reserve at both ends and half of each interior gap."""
    lo, hi, T, u, m = BANDS[mode]
    w = Q(".0199")
    low = lo - 1 - m * T - (w - m) * u
    high = hi + 1 + m * T + (w + m) * u
    # All combinations of successive meridians have local times within 1.30 s.
    diff = Q("1.30")
    delta = (Q(".100") + Q(".016") * diff + Q(".02") * u) / (Q("14.79") - Q(".016"))
    padding = m * (diff + delta) + w * delta + Q(".0017") * u
    radius = Q(".95")
    n = ceil((high - low - padding) / (2 * radius - padding))
    reserve = (2 * radius * n - (high - low) - (n - 1) * padding) / (2 * n)
    if reserve <= 0:
        raise ValueError("no rounding slack")
    step = 2 * (radius - reserve) - padding
    first = low + radius - reserve
    return [first + i * step for i in range(n)]


def coordinate(lon, offset):
    lo, hi = 48000000, 52000000
    while hi - lo > 1:
        a = (lo + hi) // 2
        if local(a / 1e6, lon)[1] < float(offset):
            lo = a
        else:
            hi = a
    lat = min((lo, hi), key=lambda a: abs(local(a / 1e6, lon)[1] - float(offset))) / 1e6
    t, y, _ = local(lat, lon)
    stamp = (
        (epoch + timedelta(milliseconds=round(t * 1000)))
        .isoformat(timespec="milliseconds")
        .replace("+00:00", "Z")
    )
    return f"{lat:.6f}", f"{lon:.2f}", stamp, f"{y:.5f}"


def generate():
    if sha256((HERE / "plan.md").read_bytes()).hexdigest() != SPEC:
        raise ValueError("changed placement target")
    stream = StringIO()
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(COLUMNS)
    parts = {}
    positions = []
    for band in BANDS:
        seq = centers(band)
        parts[band] = [f"{z.numerator}/{z.denominator}" for z in seq]
        for i, z in enumerate(seq, 1):
            pair = []
            for j, lon in LONGITUDES.items():
                name = f"{j}{band[0].upper()}{i}"
                writer.writerow([name, band, i, *coordinate(lon, z), "SIMULATED"])
                pair.append(name)
            positions.append(pair)
    data = stream.getvalue().encode("ascii")
    cert = {
        "plan_sha256": SPEC,
        "field": "ABSTAIN",
        "observations": 0,
        "event_sha256": sha256((base / "event.json").read_bytes()).hexdigest(),
        "status": "hypothetical_crossing",
        "sites_sha256": sha256(data).hexdigest(),
        "columns": positions,
        "design_targets_km": parts,
        "primary": [a for a, b in positions],
        "full": [s for pair in positions for s in pair],
        "lower_bound_witnesses_km": [-92, -90, -88, -86, -84, 64, 66, 68, 70, 72, 74],
        "conditional_bound": "1/25",
        "record_start": "2026-12-21T00:36:00Z",
        "record_stop": "2026-12-21T00:40:01Z",
    }
    return {
        "simulated.csv": data,
        "certificate.json": (
            json.dumps(cert, indent=2, sort_keys=True) + "\n"
        ).encode(),
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write", action="store_true")
    args = cli.parse_args()
    for key, buf in generate().items():
        path = HERE / key
        if args.write and not path.exists():
            with path.open("xb") as f:
                f.write(buf)
        if buf != path.read_bytes():
            raise ValueError("changed " + key)
        print(key, sha256(buf).hexdigest())
