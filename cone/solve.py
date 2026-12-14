"""Find a conditional cover and independent-set witnesses. No real observing sites."""

import argparse
import csv
import io
import json
import math
from fractions import Fraction as Q
from hashlib import sha256
from pathlib import Path

from equator import projection
from transit.layout import coordinate

HERE = Path(__file__).resolve().parent
PLAN = "9958fac31a223197519ec283892fc04aa93493f1dc094a5d4348c90329ce264d"


def width():
    # The verifier independently reconstructs all projections and constants.
    radius = 19.99 * 4.95 / (1 + 0.0988**3)
    y = radius * math.cos(max(0.0, math.acos(projection()) - math.radians(10)))
    # Common 10 km transverse path error, along-plane displacement and station error.
    extent = y + 10 + 0.022 / 14.76 * (math.sqrt(radius**2 - y**2) + 10.05)
    return y, extent


def packing(radius):
    # Use rational witness heights strictly within the largest projected axis.
    edge = math.floor(radius * 100) / 100

    def stretched(y):
        q = min(edge, max(-edge, y))
        arc = math.copysign(edge - math.sqrt(max(0, edge * edge - q * q)), q)
        return y - 0.00245 * q - 0.004 * arc

    end = edge + 10
    high = stretched(end)
    n = math.ceil(2 * high / 1.9)
    ys = [-end]
    for k in range(1, n - 1):
        target = high * (2 * k / (n - 1) - 1)
        lo, hi = -end, end
        for _ in range(52):
            mid = (lo + hi) / 2
            if stretched(mid) < target:
                lo = mid
            else:
                hi = mid
        ys.append((lo + hi) / 2)
    ys.append(end)
    return [round(x * 10**6) for x in ys]


def place(limit):
    # Allow 1.1 m between each neighboring pair for time evolution.
    m = math.ceil((limit * 2 - 0.0011) / (1.9 - 0.0011))
    # Round the outer targets outward with 1 cm of spare endpoint coverage.
    end = Q(math.ceil((limit - 0.95 + 0.010) * 1000), 1000)
    return [end * (Q(2 * j, m - 1) - 1) for j in range(m)]


def layout():
    if sha256((HERE / "plan.md").read_bytes()).hexdigest() != PLAN:
        raise ValueError("changed conditional support")
    amp, limit = width()
    z = place(limit)
    witnesses = packing(amp)
    stream = io.StringIO()
    w = csv.writer(stream, lineterminator="\n")
    w.writerow(["ID", "lat_N", "lon_E", "nominal_UTC", "nominal_normal_km", "status"])
    for row, lon in (("A", 8.0), ("B", 8.25)):
        for j, y in enumerate(z):
            w.writerow([f"C{row}{j + 1:03d}", *coordinate(lon, y), "SIMULATED"])
    data = stream.getvalue().encode("ascii")
    doc = {
        "plan_sha256": PLAN,
        "table_sha256": sha256(data).hexdigest(),
        "field": "ABSTAIN",
        "observations": 0,
        "simulated_only": True,
        "record_UTC": ["2026-12-21T00:36:00Z", "2026-12-21T00:40:01Z"],
        "conditional_miss": "1/25",
        "threshold": "1/20",
        "witness_time_s": -30,
        "witness_clamp_mm": math.floor(amp * 100) * 10000,
        "witness_heights_mm": witnesses,
        "count": {"lower": len(witnesses), "upper": len(z)},
        "one_loss": {"lower": 2 * len(witnesses), "upper": 2 * len(z)},
    }
    return {
        "simulated.csv": data,
        "certificate.json": (json.dumps(doc, indent=2, sort_keys=True) + "\n").encode(),
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write", action="store_true")
    args = cli.parse_args()
    for path, data in layout().items():
        dest = HERE / path
        if args.write and not dest.exists():
            with dest.open("xb") as f:
                f.write(data)
        if dest.read_bytes() != data:
            raise ValueError("changed " + path)
        print(path, sha256(data).hexdigest())
