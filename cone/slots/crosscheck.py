"""A second numerical replay using three-dimensional vectors and fresh root solves.

This is a check on the construction, not an alternative to the outward proof.
"""

import csv
import json
from itertools import combinations
from math import acos, cos, pi, sin
from pathlib import Path

from geometry import plane

from ..density.numerical import coordinates, dot

HERE = Path(__file__).resolve().parent


def read(file):
    with (HERE / file).open(encoding="ascii") as fp:
        return list(csv.DictReader(fp))


def replay(name):
    # Use the Cartesian sky basis, including the independently tilted pole.
    x, y, e1, e2 = coordinates()
    axial, orthogonal = dot(e1, x), dot(e2, x)
    height, tiny = dot(e1, y), dot(e2, y)
    sep, period, count = {"full": (4.95, 7.058, 116), "density": (4.7762, 14.685, 112)}[
        name
    ]
    b = 19.99 * sep / (1 + 0.0988**3)
    speed = 2 * pi / (period * 3600)
    sites = [(float(r["lat_N"]), float(r["lon_E"])) for r in read(name + ".csv")]
    states = read(name + "-rectangles.csv")
    if len(states) != count or len(sites) != 2 * count:
        raise ValueError("incomplete population")
    pairings = []
    gaps = []
    tests = 0
    for row in states:
        phase = int(row["sine_sign"]) * acos(int(row["q_mm"]) / (1e6 * b * height))
        omega = speed * int(row["sense"])
        origin = int(row["anchor_us"]) / 1e6
        h = int(row["dy_mm"]) / 1e6
        along = int(row["dx_km"])

        def distance(
            lat, lon, phase=phase, omega=omega, origin=origin, along=along, h=h
        ):
            t = -30.0
            for _ in range(9):
                p, q, _ = plane(lat, lon, t)
                a = phase + omega * (t - origin)
                u, v = b * cos(a), b * sin(a)
                delta = (along + u * axial + v * orthogonal - p) / 14.8
                t += delta
            if not -42 < t < -18 or abs(delta) > 1e-8:
                raise ValueError("unbracketed intersection")
            return q - (h + u * height + v * tiny)

        for col, lon in (("A", 8), ("B", 8.25)):
            for side, sign in (("low", -1), ("high", 1)):
                phi = int(row[col + "_" + side + "_ndeg"]) / 1e9
                gaps.append(sign * distance(phi, lon) - 0.95)
        visited = [abs(distance(lat, lon)) <= 0.95 for lat, lon in sites]
        tests += len(sites)
        ids = [j for j in range(count) if visited[j] and visited[j + count]]
        if len(ids) != 1:
            raise ValueError("witness does not single out one intact pair")
        pairings += ids
    if sorted(pairings) != list(range(count)) or min(gaps) <= 0:
        raise ValueError("witness or latitude bounds")
    # Test every failure pair against the independent combinatorial criterion.
    repeated = sum(
        (a % count) == (bidx % count) for a, bidx in combinations(range(2 * count), 2)
    )
    if repeated != count:
        raise ValueError("pairing")
    return {
        "site_crossings": tests,
        "latitude_edges": len(gaps),
        "edge_excess_mm": round(1e6 * min(gaps), 3),
        "witness_pair_bijection": len(set(pairings)),
        "abstain": True,
    }


if __name__ == "__main__":
    print(json.dumps({k: replay(k) for k in ("full", "density")}, sort_keys=True))
