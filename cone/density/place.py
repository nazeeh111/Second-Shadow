"""Propose a full-phase deployment after applying the density cut."""

import argparse
import csv
import json
from hashlib import sha256
from io import StringIO
from math import ceil, copysign, sqrt
from pathlib import Path

from transit.layout import coordinate

HERE = Path(__file__).resolve().parent
SPEC = "5e4190ca4813e0319e3a5c460b84571bb07a3685ec28022ca5751c029d6beed3"


def stretch(x):
    q = min(94.72, max(-94.72, x))
    variation = copysign(94.72 - sqrt(94.72**2 - q**2), q)
    return x - 0.00013 * q - 0.00177 * variation


def pack():
    side = 104.72
    v = stretch(side)
    n = ceil(2 * v / 1.9)
    nodes = [-side]
    for j in range(1, n - 1):
        a, b = -side, side
        target = v * (2 * j / (n - 1) - 1)
        for _ in range(55):
            mid = (a + b) / 2
            if stretch(mid) < target:
                a = mid
            else:
                b = mid
        nodes.append((a + b) / 2)
    nodes.append(side)
    return [round(x * 10**6) for x in nodes]


def propose():
    if sha256((HERE / "plan.md").read_bytes()).hexdigest() != SPEC:
        raise ValueError("density definition")
    n = ceil(2 * 104.76 / 1.898)
    out = StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(["ID", "lat_N", "lon_E", "nominal_UTC", "nominal_normal_km", "status"])
    for key, lon in (("DA", 8.0), ("DB", 8.25)):
        for j in range(n):
            w.writerow(
                [
                    f"{key}{j + 1:03d}",
                    *coordinate(lon, 104.1 * (2 * j / (n - 1) - 1)),
                    "SIMULATED",
                ]
            )
    table = out.getvalue().encode("ascii")
    levels = pack()
    bound = {
        "spec": SPEC,
        "witness_heights_mm": levels,
        "rows_sha256": sha256(table).hexdigest(),
        "conditional": [len(levels), n],
        "fixed_single_loss": [2 * len(levels), 2 * n],
        "simulation": True,
        "observations": 0,
        "field": "ABSTAIN",
        "conditional_upper": "1/25",
    }
    return {
        "simulated.csv": table,
        "certificate.json": (
            json.dumps(bound, sort_keys=True, indent=2) + "\n"
        ).encode(),
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write", action="store_true")
    args = cli.parse_args()
    for filename, data in propose().items():
        file = HERE / filename
        if args.write and not file.exists():
            with file.open("xb") as f:
                f.write(data)
        if file.read_bytes() != data:
            raise ValueError("proposal changed")
        print(filename, sha256(data).hexdigest())
