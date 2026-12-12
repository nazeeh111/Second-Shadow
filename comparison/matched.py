"""Optimize one-chord and two-chord policies on the same postulated Aeolia bands."""

import csv
import json
from collections import defaultdict
from fractions import Fraction as F
from itertools import combinations, pairwise
from pathlib import Path

from geometry import local

from .arrokoth import reproduce

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
BANDS = ((-92, -84), (64, 74))
# Probability weights sum to 192. A uniform location in each inner band
# convolved with the same U[-1,1] error has two one-km ramps at each end.
MASS = {-92 + i: v for i, v in enumerate((4, 12, 16, 16, 16, 16, 12, 4))}
MASS.update({64 + i: v for i, v in enumerate((3, 9, 12, 12, 12, 12, 12, 12, 9, 3))})
NODES = tuple(x for a, b in BANDS for x in range(a, b + 1))
RESULT = HERE / "results.json"


def require(x, reason):
    if not x:
        raise ValueError(reason)


def scores(layout):
    chosen = set(layout)
    hist = [0, 0, 0]
    for x, w in MASS.items():
        hist[(x in chosen) + (x + 1 in chosen)] += w
    return hist[1] + hist[2], hist[2]


def frontier(items):
    # No less mass in either coordinate and strictly more in one is better.
    high = -1
    result = {}
    for x, y in sorted(items, reverse=True):
        if y > high:
            result[x, y] = items[x, y]
            high = y
    return result


def joint(grid, n):
    # States with the same cardinality and last selection admit exactly
    # the same continuations. Prune only within each such state.
    states = {(0, False): {(0, 0): ()}}
    for x in grid:
        w = MASS.get(x - 1, 0)
        future = defaultdict(dict)
        for (k, prev), costs in states.items():
            for here in range(1 + int(k < n)):
                nxt = future[k + here, bool(here)]
                for (a, b), layout in costs.items():
                    key = (a + w * int(prev or here), b + w * int(prev and here))
                    team = layout + (x,) * here
                    if key not in nxt or team < nxt[key]:
                        nxt[key] = team
        states = {q: frontier(r) for q, r in future.items()}
    out = {}
    for q, plans in states.items():
        if q[0] == n:
            for k, v in plans.items():
                out[k] = min(v, out.get(k, v))
    result = frontier(out)
    require(all(scores(u) == k for k, u in result.items()), "bad continuation")
    return result


def arrays(grid, n):
    def progressions(size):
        for a, b in combinations(grid, 2):
            pitch = b - a
            line = tuple(a + t * pitch for t in range(size))
            if all(x in grid for x in line):
                yield line, pitch

    regular = [line for line, _ in progressions(n)]
    halves = set()
    for left, p in progressions(n // 2):
        for right, q in progressions(n - n // 2):
            if p == q and (left[0] - right[0]) % p * 2 == p:
                halves.add(tuple(sorted(left + right)))
    return regular, sorted(halves)


def describe(team):
    a, b = scores(team)
    return {
        "offsets_km": list(team),
        "at_least_one": a,
        "at_least_two": b,
        # A zero-length point cannot be missed while both adjacent
        # open cells are covered, because finite coverage sets are closed.
        "conditional_upper_percent": [4 if a == 192 else 100, 5 if b == 192 else 100],
    }


def compare(h, n):
    grid = tuple(h["grid"])
    require(
        len(grid) == 28
        and grid == tuple(sorted(set(grid)))
        and set(NODES) <= set(grid),
        "grid",
    )
    ordered = joint(grid, n)
    uniform, stagger = arrays(grid, n)

    def optimize(choices, reverse):
        def key(u):
            a, b = scores(u)
            return (-b, -a, u) if reverse else (-a, -b, u)

        return describe(min(choices, key=key)) if choices else None

    return {
        "original": {k: describe(row["km"]) for k, row in h["budgets"][str(n)].items()},
        "new": {
            label: {
                "one_first": optimize(group, False),
                "two_first": optimize(group, True),
            }
            for label, group in [
                ("regular", uniform),
                ("half_stagger", stagger),
                ("unrestricted", ordered.values()),
            ]
        },
        "frontier": [describe(u) for u in ordered.values()],
        "regular_count": len(uniform),
        "half_stagger_count": len(stagger),
    }


def points():
    with (ROOT / "sites.csv").open() as stream:
        rows = list(csv.DictReader(stream))
    require(
        len(rows) == 56 and all(r["status"] == "SIMULATED" for r in rows),
        "not the simulated grid",
    )
    by_id = {
        r["ID"]: (
            int(r["offset_km"]),
            F(str(local(float(r["lat_N"]), float(r["lon_E"]), 0)[1])),
        )
        for r in rows
    }
    require(len(by_id) == 56, "repeated ID")
    for name, (x, z) in by_id.items():
        require(
            name in (f"A{x:+d}", f"B{x:+d}") and abs(z - x) < F(1, 100),
            "unexpected center",
        )
    return by_id


def floor_depth(intervals):
    # Probe every distinct open cell and both closed support endpoints.
    low = len(intervals)
    for a, b in BANDS:
        cut = sorted({a, b} | {z for span in intervals for z in span if a < z < b})
        for p in [a, b] + [(F(x) + F(y)) / 2 for x, y in pairwise(cut)]:
            low = min(low, sum(l <= p <= r for l, r in intervals))
    return low


def deploy(sites, capacity, eroded, loss):
    pool = {k: v for k, v in sites.items() if capacity == 2 or k.startswith("A")}
    target = 2 + loss
    radius = F(19, 20) if eroded else F(1)
    intervals = {
        name: (c - radius, c + radius)
        for name, xy in pool.items()
        for c in [xy[int(eroded)]]
    }
    # An interval multicover on all open cells. At the first deficient
    # coordinate replace any shorter choice by the farthest-reaching unused
    # interval. Earlier coverage is already established by the fixed prefix.
    team = []
    for a, b in BANDS:
        cut = sorted(
            {a, b} | {z for span in intervals.values() for z in span if a < z < b}
        )
        for x, y in pairwise(cut):
            probe = (F(x) + F(y)) / 2
            eligible = [k for k, (l, r) in intervals.items() if l <= probe <= r]
            needed = target - sum(k in team for k in eligible)
            if needed <= 0:
                continue
            choices = sorted(
                (k for k in eligible if k not in team),
                key=lambda k: (-intervals[k][1], k),
            )
            if len(choices) < needed:
                return {"feasible": False, "maximum_at_obstruction": len(eligible)}
            team.extend(choices[:needed])
    require(floor_depth([intervals[k] for k in team]) >= target, "uncovered cell")
    if loss:
        for name in team:
            require(
                floor_depth([intervals[k] for k in team if k != name]) >= 2,
                "unprotected loss",
            )
    return {
        "feasible": True,
        "count": len(team),
        "instruments": sorted(team),
        "deletions_verified": len(team) if loss else 0,
        "conditional_upper_percent": 5,
    }


def result():
    h = json.loads((ROOT / "certificate.json").read_bytes())["hypothetical"]
    sites = points()
    return {
        "field": "ABSTAIN",
        "domain": "simulated sites only",
        "loss_condition": "fixed deletion with conditional survivor guarantees",
        "mass_denominator": 192,
        "arrokoth": reproduce(),
        "matched": {str(n): compare(h, n) for n in (6, 9)},
        "two_required": [
            {
                "capacity": m,
                "radius_m": 950 if eroded else 1000,
                "losses": loss,
                **deploy(sites, m, eroded, loss),
            }
            for m in [1, 2]
            for eroded in [False, True]
            for loss in [0, 1]
        ],
    }


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    settings = parser.parse_args()
    data = result()
    raw = json.dumps(data, indent=2) + "\n"
    if settings.write:
        RESULT.write_text(raw)
    else:
        require(RESULT.read_text() == raw, "comparator evidence changed")
    for n, view in data["matched"].items():
        for label, choices in view["new"].items():
            print(
                n,
                label,
                [
                    (v["at_least_one"], v["at_least_two"]) if v else None
                    for v in choices.values()
                ],
            )
        print(len(view["frontier"]), "nondominated objective pairs")
    for v in data["two_required"]:
        print(v["capacity"], v["radius_m"], v["losses"], v.get("count", "infeasible"))
