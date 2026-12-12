"""Independent verifier. No planner imports. Fail on any unrecognized certificate."""

import hashlib
import json
import math
import sys
from fractions import Fraction as F
from pathlib import Path

from optimality import objective, optima

root = Path(__file__).resolve().parent


def require(ok, what):
    if not ok:
        raise ValueError(what)


def contained(row):
    """Independently bound sin from above at the most distant endpoint."""
    R, D, A, P, f = (F(str(row[k])) for k in ("R", "d", "a", "h", "uniform_lower"))
    if f == 0:
        return True
    x = F("3.141592653589793239") * (f / 2 + 1 / (3 * P))
    if not 0 < x < 1:
        return False
    # Alternating series through the positive x^13 term.
    upper = sum((-1)**j * x**(2*j+1) / math.factorial(2*j+1) for j in range(7))
    return A * upper + D / 2 <= R


def regular_or_staggered(y):
    from itertools import combinations

    def gaps(u):
        return {b - a for a, b in zip(u, u[1:])}

    if len(gaps(y)) == 1:
        return True
    for left in combinations(y, len(y) // 2):
        right = sorted(set(y) - set(left))
        steps = gaps(left) | gaps(right)
        if len(steps) == 1:
            step = steps.pop()
            if 2 * ((right[0] - left[0]) % step) == step:
                return True
    return False


def verify(path):
    for filename, expected in {
        "prereg.sha256": "05b26f9c8a266063529808c0113d3510f30fee3664dc2203ccba4dac088c0fb3",
        "forecast.json": "80bdd37c1412cdd5c9ddeadc9e76a72439a3ade0d31321a21e384817781850f7",
        "gaia/scales.json": "ab23f605292298ded65c2e263bcf36a7611fa1163dc0c0f72403ea9f8abe385f",
        "sites.csv": "3260bac62b907c78b4bbbb2127da01a47373bb81704e7e265984d6fea4a1f943",
    }.items():
        require(
            hashlib.sha256((root / filename).read_bytes()).hexdigest() == expected,
            filename,
        )
    for line in (root / "prereg.sha256").read_text().splitlines():
        sha, name = line.split()
        require(hashlib.sha256((root / name).read_bytes()).hexdigest() == sha, name)

    def unique(pairs):
        out = {}
        for k, v in pairs:
            require(k not in out, "duplicate key " + k)
            out[k] = v
        return out

    c = json.loads(Path(path).read_text(), object_pairs_hook=unique)

    def finite(node):
        if isinstance(node, dict):
            for child in node.values():
                finite(child)
        elif isinstance(node, list):
            for child in node:
                finite(child)
        elif type(node) is not str:
            require(type(node) in (int, float) and math.isfinite(node), "bad value")

    finite(c)
    require(
        set(c)
        == {"field", "threshold", "density_check", "edge_on_bounds", "hypothetical"},
        "schema",
    )
    require(c["field"] == "ABSTAIN" and c["threshold"] == 0.05, "field decision")
    g = c["edge_on_bounds"]
    require(len(g) == 16, "missing alternatives")
    spec = json.loads((root / "dr4-protocol.json").read_text())
    e = json.loads((root / "event.json").read_text())

    def check(name, R, D, A, P):
        w = g[name]
        require(
            set(w) == {"R", "d", "a", "h", "uniform_lower", "worst_lower"},
            name + " keys",
        )
        for key, x in zip(("R", "d", "a", "h"), (R, D, A, P)):
            require(abs(w[key] - x) < 1e-9, name + " " + key)
        # Inspect distance at extreme time, and tightness if reporting a positive arc.
        f = w["uniform_lower"]
        require(math.isfinite(f) and 0 <= f <= 1, name)
        require(contained(w), name + " outward interval")
        limit = (R - D / 2) / A
        reach = math.pi * f / 2 + math.pi / (3 * P)
        require(
            reach < math.pi / 2
            and (
                abs(math.sin(reach) - limit) < 1e-12
                or (f == 0 and math.sin(reach) >= limit)
            ),
            name + " arc",
        )
        require(w["worst_lower"] == int(f > 0), name + " worst")

    for i, row in enumerate(e["windows"], 1):
        for k in (1, 2):
            check(f"GM{i}.{k}", e["primary_km"] / 2, row[4 * k + 2], row[4 * k], row[1])
    for i, period in enumerate(spec["periods_h"], 1):
        for j in ("1", "2"):
            k = spec["ratios"][int(j) - 1]
            for convention in ["area_equivalent", "primary"]:
                R = spec["primary_radius_km"]
                if convention == "area_equivalent":
                    R /= math.sqrt(1 + k * k)
                check(
                    f"DR4.{j}.{convention}.{i}",
                    R,
                    2 * R * k,
                    R * spec["relative_radii"][int(j) - 1],
                    period,
                )
    # Rigorous alternative proof using sin x <= x and pi < 22/7.
    # f=0.059 strictly exceeds 0.05. No quadrature or floating arithmetic.
    arc = (F(59, 2000) + F(1200, 3600) / F("14.27")) * F(22, 7)
    require(arc * F("104.78") + F("2.15") < F("19.7"), "containment")
    require(g["GM2.1"]["uniform_lower"] > 0.059, "witness")
    # Additional radius within the declared GM2 first branch. Exact 10% witness.
    sub = c["density_check"]
    require(set(sub) == set(g["GM2.1"]), "density keys")
    row = e["windows"][1]
    require(
        row[4] - row[5] <= sub["a"] <= row[4] + row[5]
        and sub["R"] + row[6] / 2 + 1 <= sub["a"]
        and (row[6], row[1], e["primary_km"] / 2) == (sub["d"], sub["h"], sub["R"]),
        "membership",
    )
    require(
        [sub[k] for k in ("R", "d", "a", "h")] == [19.7, 4.3, 72, 14.27],
        "interior orbit",
    )
    require(
        (F(1, 20) + F(1, 3) / F("14.27")) * F(22, 7) * 72 + F("2.15") < F("19.7"), "10%"
    )
    require(
        sub["worst_lower"] == 1
        and contained(sub)
        and 0.10 < sub["uniform_lower"] < 0.12
        and abs(
            math.sin(math.pi * (sub["uniform_lower"] / 2 + 1 / (3 * 14.27))) * 72
            - 17.55
        )
        < 1e-11,
        "interior bound",
    )
    h = c["hypothetical"]
    require(
        set(h) == {"grid", "layout", "lower_by_length", "budgets"}, "hypothesis schema"
    )
    grid = list(range(-92, -82)) + list(range(-71, 50, 20)) + list(range(64, 75))
    require(h["grid"] == grid, "candidate drift")

    # Independent continuous sweep. Sum lengths in each band, gross width bounds count.
    def cover(y):
        for a, b in [(-92, -84), (64, 74)]:
            pos = a
            for t in sorted(y):
                if t - 1 <= pos:
                    pos = max(pos, t + 1)
            if pos < b:
                return False
        return True

    def valid(y, n):
        return len(y) == len(set(y)) == n and all(
            type(t) == int and t in grid for t in y
        )

    require(
        cover(h["layout"])
        and valid(h["layout"], 9)
        and h["lower_by_length"] == (8 + 10) / 2,
        "minimum",
    )
    require(set(h["budgets"]) == {"6", "9"}, "budget")
    for n, plans in h["budgets"].items():
        require(
            set(plans)
            == {
                "minimax",
                "detection_first",
                "uniform",
                "uniform_mean",
                "Arrokoth_adaptation",
            },
            "methods",
        )
        best = optima(tuple(grid), int(n))
        for name, r in plans.items():
            require(
                set(r)
                == {"km", "mean_hit", "two_hit", "mean_miss_by_mode", "worst_P0_bound"},
                "plan schema",
            )
            y = r["km"]
            require(valid(y, int(n)) and sorted(y) == y, name)
            require(objective(y) == best[name], "suboptimal " + name)
            require(len(r["mean_miss_by_mode"]) == 2, "mode count")
            if name == "Arrokoth_adaptation":
                require(regular_or_staggered(y), "stagger spacing")
            require(r["worst_P0_bound"] == (0.04 if cover(y) else 1), "coverage")
            if name.startswith("uniform"):
                require(len(set(b - a for a, b in zip(y, y[1:]))) == 1, "spacing")
            # Box-sum CDF by positive-part inclusion/exclusion, on cells between interval ends.
            p = [0, 0]
            q = 0
            for j, (a, b) in enumerate([(-91, -85), (65, 73)]):

                def C(x, a=a, b=b):
                    return F(
                        sum(
                            sign * max(x - edge, 0) ** 2
                            for sign, edge in [
                                (1, a - 1),
                                (-1, a + 1),
                                (-1, b - 1),
                                (1, b + 1),
                            ]
                        ),
                        4 * (b - a),
                    )

                ends = sorted(set(t + d for t in y for d in [-1, 1]))
                for l, u in zip(ends, ends[1:]):
                    m = sum(2 * abs(t - (l + u) / 2) < 2 for t in y)
                    if m:
                        p[j] += C(u) - C(l)
                    if m >= 2:
                        q += (C(u) - C(l)) / 2
                require(abs(r["mean_miss_by_mode"][j] + p[j] - 1) < 1e-12, "mode")
            require(
                abs(sum(p) / 2 - r["mean_hit"]) < 1e-12
                and abs(q - r["two_hit"]) < 1e-12,
                "mass",
            )
    require(h["budgets"]["9"]["minimax"]["worst_P0_bound"] == 0.04, "success")
    print(
        "PASS · geometric veto >5%, 16 cases, hypothetical 9 optimal, all matched optima"
    )


if __name__ == "__main__":
    verify(sys.argv[1] if len(sys.argv) > 1 else root / "certificate.json")
