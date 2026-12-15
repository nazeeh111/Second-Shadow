"""A post hoc uniform-spacing alternative, with one fitted row origin."""

import argparse
import csv
import io
from fractions import Fraction as Q
from hashlib import sha256

from transit.earth import interval, need
from transit.layout import coordinate

from .. import model as m
from . import check, returns

HEIGHT = Q("107.255")
OFFSET = Q(".0004")


def station(j, n, b):
    return HEIGHT * (2 * j - n + 1) / (n - 1) + OFFSET * b


def produce(n):
    buf = io.StringIO()
    stream = csv.writer(buf, lineterminator="\n")
    stream.writerow(
        ["ID", "lat_N", "lon_E", "nominal_UTC", "nominal_normal_km", "status"]
    )
    for side, lon in enumerate((8.0, 8.25)):
        for i in range(n):
            stream.writerow(
                [
                    f"F{'AB'[side]}{i + 1:03d}",
                    *coordinate(lon, station(i, n, side)),
                    "SIMULATED",
                ]
            )
    return buf.getvalue().encode("ascii")


def audit(n, buf):
    event, _, _ = check.inputs()
    frame, rates = m.track(event)
    _, coef = check.monotonicity(event)
    limits = check.family("full")
    found = list(csv.DictReader(io.StringIO(buf.decode("ascii"))))
    grid = check.rows(found, "F", n, frame)
    # The first-order bound for z includes both signs of ground velocity.
    # Evaluate the normal coordinate on the actual root enclosure to check
    # sub-decimetre placement rounding without this extra padding.
    widths = []
    for i, pair in enumerate(grid):
        for side, site in enumerate(pair):
            lat = interval(found[i + side * n]["lat_N"])
            y = frame(lat, interval(site["lon"]), site["t"])[1]
            widths.append((y - station(i, n, side)).mag())
    need(max(widths) < Q("0.00006"), "not a rounded uniform target")
    summary = check.coverage(grid, rates, limits, coef)
    if summary["passes"]:
        summary["unique_pair_margin_mm"] = check.unique_hits(grid, limits)
    return {
        "field": "ABSTAIN",
        "observations": 0,
        "pairs": n,
        "step_km": str(2 * HEIGHT / (n - 1)),
        "row_shift_mm": int(OFFSET * 10**6),
        "largest_rounding_um_upper": int(max(widths) * 10**9) + 1,
        "table_sha256": sha256(buf).hexdigest(),
        "bound": summary,
    }


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--write", action="store_true")
    opts = ap.parse_args()
    n = returns.verified()["full"]
    proposed = produce(n)
    dest = check.HERE / "shifted.csv"
    if opts.write and not dest.exists():
        with dest.open("xb") as f:
            f.write(proposed)
    need(proposed == dest.read_bytes(), "location drift")
    result = audit(n, dest.read_bytes())
    print(result)
    dest = check.HERE / "shifted.json"
    buf = check.encoded(result)
    if opts.write and not dest.exists():
        with dest.open("xb") as f:
            f.write(buf)
    need(dest.read_bytes() == buf, "result drift")
