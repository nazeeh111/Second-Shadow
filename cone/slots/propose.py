"""Floating search proposes admissible latitude rectangles. Verification is separate."""

import argparse
import csv
import io
import json
import math
from fractions import Fraction as Q
from hashlib import sha256
from itertools import product
from pathlib import Path

from geometry import local, plane
from transit.layout import coordinate

HERE = Path(__file__).resolve().parent
PLAN = "bca31b426053e677a390d816e1f18a3a5fe3a306c1b370df1eabbbfdbd2409dc"
# Approximate projected rotation axis from the earlier mixed-row search.
# None of these floating constants or numerical roots is trusted by the proof.

KIND = {"full": (4.95, 7.058), "density": (4.7762, 14.685)}
LONG = (8.0, 8.25)
N = 0.1177598122
X, Y, Z = 0.5480752178879346, 0.28841072831018477, 0.7851323502013413
U = math.sqrt(1 - Y * Y)
F = math.sqrt(1 - N * N)
MM = 1_000_000
MARGIN = 0.00000012


def sample(domain):
    s, h = KIND[domain]
    return 19.99 * s / (1 + 0.0988**3), math.tau / (3600 * h)


def state(domain, q, sign, direction, shift):
    b, w = sample(domain)
    phi = sign * math.acos(q / (F * b))

    def ph(theta):
        return (
            -b * (N * X * math.cos(theta) + Z * math.sin(theta)) / U + shift,
            b * F * math.cos(theta),
        )

    anchor = round((-30 + ph(phi)[0] / 14.8) * MM) / MM

    def at(t):
        return ph(phi + direction * w * (t - anchor))

    return at, anchor


def vertical(lat, lon, at):
    t = -30
    for _ in range(7):
        x, y, _ = plane(lat, lon, t)
        p, q = at(t)
        t += (p - x) / 14.8
    if abs(x - p) > 1e-6:
        raise ValueError("time")
    return y - q


def endpoint(lon, at, level):
    lat = 50.0 + level / 100
    t = -30
    for _ in range(10):
        x, y, _ = plane(lat, lon, t)
        p, q = at(t)
        lat += (level + q - y) / 98
        t += (p - x) / 14.8
    if abs(x - p) > 2e-7 or abs(y - q - level) > 2e-7:
        raise ValueError((lat, x - p, y - q - level))
    return lat, t


def shape(domain, cut, prev=None):
    b, _ = sample(domain)
    cap = math.floor((F * b - 0.00002) * MM) / MM
    lat = prev["box"][cut][1][0] + MARGIN if prev is not None else 0.0
    z = local(lat, LONG[cut])[1] + 0.95 if lat else None
    q = (
        -cap
        if not lat
        else min(cap, max(-cap, z - 9.7 if z > 9.7 else z + 9.7 if z < -9.7 else 0.0))
    )
    q = round(q * MM) / MM
    options = []
    for sign, direction, shift in product((-1, 1), (-1, 1), (-10, 10)):
        at, anchor = state(domain, q, sign, direction, shift)
        normal = (
            math.ceil((vertical(lat, LONG[cut], at) + 0.950002) * MM) / MM
            if lat
            else -10.0
        )
        if abs(normal) > 10:
            continue
        edge = [
            (endpoint(lon, at, normal - 0.95), endpoint(lon, at, normal + 0.95))
            for lon in LONG
        ]
        options.append(
            {
                "q": q,
                "anchor": anchor,
                "sign": sign,
                "direction": direction,
                "shift": shift,
                "normal": normal,
                "box": edge,
            }
        )
    if not options:
        return
    return min(options, key=lambda item: item["box"][1 - cut][1][0])


def search(domain, first):
    """Separate consecutive rectangles on alternating meridians."""
    rows = []
    for i in range(124):
        pick = shape(domain, (first + i) % 2, rows[-1] if rows else None)
        if not pick:
            break
        rows.append(pick)
    return rows


def table(columns, entries):
    stream = io.StringIO()
    out = csv.writer(stream, lineterminator="\n")
    out.writerow(columns)
    out.writerows(entries)
    return stream.getvalue().encode("ascii")


def rectangles(rows):
    cols = ["q_mm", "anchor_us", "sine_sign", "sense", "dx_km", "dy_mm"]
    for name in ("A", "B"):
        for direction in ("low", "high"):
            cols.extend([f"{name}_{direction}_ndeg", f"{name}_{direction}_us"])
    output = []
    for w in rows:
        data = [
            round(w["q"] * MM),
            round(w["anchor"] * MM),
            w["sign"],
            w["direction"],
            w["shift"],
            round(w["normal"] * MM),
        ]
        for pair in w["box"]:
            for side, (lat, t) in zip((-1, 1), pair, strict=True):
                # Widen the floating inverse by about 2.4 mm per edge.
                data.extend([round(lat * 10**9) + 24 * side, round(t * MM)])
        output.append(data)
    return table(cols, output)


def grid(tag, n, end, bend):
    rows = []
    for key, lon in zip("AB", LONG, strict=True):
        for j in range(n):
            desired = Q(end) * Q(2 * j - n + 1, n - 1) + Q(bend) * j * (j - n + 1)
            rows.append(
                [f"{tag}{key}{j + 1:03d}", *coordinate(lon, desired), "SIMULATED"]
            )
    return table(
        ["ID", "lat_N", "lon_E", "nominal_UTC", "nominal_normal_km", "status"], rows
    )


def proposals():
    if sha256((HERE / "plan.md").read_bytes()).hexdigest() != PLAN:
        raise ValueError("changed objective")
    products = {}
    ledger = {
        "plan": PLAN,
        "field": "ABSTAIN",
        "observations": 0,
        "simulated": True,
        "families": {},
    }
    for name in KIND:
        attempts = [search(name, k) for k in (0, 1)]
        chosen = max(attempts, key=len)
        n = len(chosen)
        entry = {"packing_counts": [len(v) for v in attempts], "pairs": n}
        tag = "K" if name == "full" else "R"
        products[name + "-rectangles.csv"] = rectangles(chosen)
        if name == "full":
            products["uniform.csv"] = grid("U", n, "107.255", 0)
            products["full.csv"] = grid(tag, n, "107.255", "0.000007")
        else:
            products["density.csv"] = grid(tag, n, "103.82", 0)
        ledger["families"][name] = entry
    ledger["tables"] = {k: sha256(v).hexdigest() for k, v in products.items()}
    products["certificate.json"] = (
        json.dumps(ledger, sort_keys=True, indent=2) + "\n"
    ).encode()
    return products


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write", action="store_true")
    opts = cli.parse_args()
    for name, data in proposals().items():
        path = HERE / name
        if opts.write and not path.exists():
            with path.open("xb") as f:
                f.write(data)
        if path.read_bytes() != data:
            raise ValueError("changed search " + name)
        print(name, sha256(data).hexdigest())
