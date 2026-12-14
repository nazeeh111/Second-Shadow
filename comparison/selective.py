"""Sensitivity to outcome-dependent loss. Never authorizes a field exclusion."""

import argparse
import json
from fractions import Fraction as F
from itertools import combinations
from math import comb
from pathlib import Path

from .matched import BANDS, HERE, floor_depth, points, require

SHARED = F(3, 100)
MISS = F(1, 100)
TARGET = F(5, 100)
FILE = HERE / "selection.json"


def exact(n, k, adaptive):
    """One missing instrument. A fixed loss leaves n-1 calibrated survivors.
    An adaptive loss can remove one success after all n responses.
    """
    require(
        type(k) is int
        and type(n) is int
        and k in (1, 2)
        and 0 <= n <= 4
        and type(adaptive) is bool,
        "invalid local problem",
    )
    if n <= k:
        return F(1)
    pool = n if adaptive else n - 1
    # At least n-k failures make a loss of one leave fewer than k hits.
    t = n - k
    bound = F(pool, t) * MISS
    require(bound <= 1, "outside small-pool domain")
    # A primal witness, conditional on no common loss. Mix the empty
    # failure set with a uniform t-subset, and check every marginal.
    distribution = {(): 1 - bound}
    for u in combinations(range(pool), t):
        distribution[u] = bound / comb(pool, t)
    require(sum(distribution.values()) == 1, "mass")
    for i in range(pool):
        require(sum(p for u, p in distribution.items() if i in u) == MISS, "marginal")
    attained = F(0)
    # Independent dual check on every one of the possible failure masks.
    for code in range(1 << pool):
        bad = tuple(j for j in range(pool) if (code >> j) & 1)
        success = pool - len(bad)
        inconclusive = max(0, success - int(adaptive)) < k
        require(int(inconclusive) <= F(len(bad), t), "duality inequality")
        if inconclusive:
            attained += distribution.get(bad, 0)
    require(attained == bound, "lower witness")
    return SHARED + (1 - SHARED) * attained


def prove():
    risk = {}
    minimum = []
    simulated = points()
    for k in (1, 2):
        for adaptive in (False, True):
            label = "adaptive" if adaptive else "fixed"
            values = [exact(n, k, adaptive) for n in range(5)]
            risk[f"{label}_{k}"] = [str(p) for p in values]
            need = next(n for n, p in enumerate(values) if p <= TARGET)
            for radius in [1000, 950]:
                # A one-unit open cell under ideal coordinates sees only
                # its two ends. An eroded integer knot sees only its own A/B.
                if radius == 950:
                    for a, b in BANDS:
                        for x in range(a, b + 1):
                            require(
                                sum(
                                    abs(z - x) <= F(19, 20)
                                    for _, z in simulated.values()
                                )
                                == 2,
                                "eroded knot",
                            )
                    expected = 20 * need if need <= 2 else None
                    occupancy = [need] * 20
                else:
                    # Disjoint adjacent pairs plus the remaining endpoint.
                    expected = sum(
                        (b - a) // 2 * need + max(0, need - 2) for a, b in BANDS
                    )
                    occupancy = [
                        (max(0, need - 2) if (x - a) % 2 == 0 else min(need, 2))
                        for a, b in BANDS
                        for x in range(a, b + 1)
                    ]
                use = []
                if expected is not None:
                    knots = [x for a, b in BANDS for x in range(a, b + 1)]
                    for x, count in zip(knots, occupancy, strict=True):
                        use.extend(f"{side}{x:+d}" for side in "AB"[:count])
                    require(len(use) == expected, "count")
                    r = F(radius, 1000)
                    locations = [simulated[s][int(radius == 950)] for s in use]
                    require(
                        floor_depth([(x - r, x + r) for x in locations]) == need,
                        "construction",
                    )
                minimum.append(
                    {
                        "required_hits": k,
                        "one_loss": label,
                        "radius_m": radius,
                        "required_occupancy": need,
                        "stations": expected,
                        "simulated_ids": use,
                    }
                )
    return {
        "field": "ABSTAIN",
        "evidence": "hypothetical conditional model only",
        "upper_and_attained_by_occupancy_0_to_4": risk,
        "minima_with_reserves": minimum,
    }


def returns(path, audited=False):
    # Keep IDs and actual projected coordinates private. Do not infer that
    # prospective error allowances automatically survive retrospective cuts.
    from planner import replay

    data = replay(path)
    r = F(19, 20)
    xs = [F(str(x)) for x in data["projected_km"]]
    depth = floor_depth([(x - r, x + r) for x in xs])
    valid = audited and not data["vetoes"]
    return {
        "field": "ABSTAIN",
        "field_credit": False,
        "action": data["action"],
        "usable_count": len(xs),
        "review_required": bool(data["vetoes"]),
        "minimum_simultaneous_coverage": depth,
        "survivor_bounds_attested": audited,
        "hypothetical_upper_percent": {
            str(k): 3 + k if valid and depth >= k else 100 for k in [1, 2]
        },
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    mode = p.add_mutually_exclusive_group()
    mode.add_argument(
        "--coverage",
        type=Path,
        help="read a private coverage.csv, reporting aggregates only",
    )
    mode.add_argument("--write", action="store_true")
    p.add_argument(
        "--mask-audited",
        action="store_true",
        help="external audit established all error bounds conditional on the fixed surviving mask",
    )
    opts = p.parse_args()
    if opts.coverage:
        from planner import return_cli

        result = return_cli(p, returns, opts.coverage, opts.mask_audited)
        print(json.dumps(result, indent=2))
    else:
        if opts.mask_audited:
            p.error("mask attestation applies only to --coverage")
        data = prove()
        if opts.write:
            FILE.write_text(json.dumps(data, indent=2) + "\n")
        else:
            require(
                json.loads(FILE.read_bytes()) == data, "changed selective loss proof"
            )
        for v in data["minima_with_reserves"]:
            print(v["required_hits"], v["one_loss"], v["radius_m"], v["stations"])
