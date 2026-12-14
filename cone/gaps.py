"""Propose circular witnesses against cross-row substitutions in the fixed layout."""

import argparse
import csv
import io
import math
from datetime import datetime
from hashlib import sha256
from pathlib import Path

from geometry import epoch, local, plane

HERE = Path(__file__).resolve().parent
PLAN = "7b681df2a9991d088a69d089b821c17aaacc61a0036e7c148adb29f7351a2539"
DATA = "0e821b14868e6c4bbb51dfa27e74d4abd83caf66fdf74973e00b411a2f2956fd"
COLUMNS = [
    "hours",
    "lower",
    "upper",
    "attempt",
    "q_mm",
    "anchor_us",
    "shift_mm",
    "status",
]


def motion(sign):
    # Approximate constants are used for search only. The checker constructs
    # both axes from the input angles and tests the resulting circular orbit.
    normal = 0.1177598122
    x, y, z = 0.5480752178879346, 0.28841072831018477, 0.7851323502013413
    b = 19.99 * 4.95 / (1 + 0.0988**3)
    amp = b * math.sqrt(1 - normal**2)
    u = math.sqrt(1 - y * y)

    def position(q, t, w):
        angle = sign * math.acos(q / amp) + w * t
        return (
            -b * (normal * x * math.cos(angle) + z * math.sin(angle)) / u,
            amp * math.cos(angle),
        )

    return position


def screen(lower, upper, period):
    sign = -1 if lower["ID"][1] == "A" else 1
    center = (float(lower["nominal_normal_km"]) + float(upper["nominal_normal_km"])) / 2
    moment = (
        sum(
            (datetime.fromisoformat(s["nominal_UTC"]) - epoch).total_seconds()
            for s in (lower, upper)
        )
        / 2
    )
    w = math.tau / (3600 * float(period))
    position = motion(sign)
    for step, cap in enumerate((96.50, 96.40, 96.35, 96.32), 1):
        q_mm = round(max(-cap, min(cap, center)) * 1e6)
        q = q_mm / 1e6
        anchor_us = round((moment + position(q, 0, w)[0] / 14.8) * 1e6)
        anchor = anchor_us / 1e6
        offsets = []
        for site in (lower, upper):
            lat = float(site["lat_N"])
            lon = float(site["lon_E"])
            t = local(lat, lon)[0]
            for _ in range(9):
                x, y, _ = plane(lat, lon, t)
                p, h = position(q, t - anchor, w)
                t -= (x - p) / 14.8
            if abs(x - p) > 1e-6:
                raise ValueError("failed solve")
            offsets.append(y - h)
        b = round(max(-10, min(10, sum(offsets) / 2)) * 1e6)
        ok = offsets[0] - b / 1e6 < -0.950001 and offsets[1] - b / 1e6 > 0.950001
        yield [
            period,
            lower["ID"],
            upper["ID"],
            step,
            q_mm,
            anchor_us,
            b,
            "proposed" if ok else "failed",
        ]
        if ok:
            break


def generate():
    data = (HERE / "simulated.csv").read_bytes()
    if (
        sha256(data).hexdigest() != DATA
        or sha256((HERE / "returns-plan.md").read_bytes()).hexdigest() != PLAN
    ):
        raise ValueError("wrong mixed-return scope")
    rows = list(csv.DictReader(io.StringIO(data.decode())))
    n = 114
    stream = io.StringIO()
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(COLUMNS)
    for period in ("7.058", "14.685"):
        for j in range(n - 1):
            for s in (0, n):
                writer.writerows(screen(rows[j + s], rows[j + 1 + n - s], period))
    return stream.getvalue().encode("ascii")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write", action="store_true")
    cfg = cli.parse_args()
    data = generate()
    dest = HERE / "gaps.csv"
    if cfg.write and not dest.exists():
        with dest.open("xb") as out:
            out.write(data)
    if data != dest.read_bytes():
        raise ValueError("different search")
    print(
        sha256(data).hexdigest(),
        data.count(b"proposed"),
        "proposals",
        data.count(b"failed"),
        "failed",
    )
