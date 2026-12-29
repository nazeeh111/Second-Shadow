"""Independent continuous coverage, reserve and arbitrary-loss checks. Use -IB."""

import argparse
import hashlib
import json
from collections import Counter
from fractions import Fraction as Q
from itertools import combinations, pairwise
from pathlib import Path

HERE = Path(__file__).resolve().parent
PLAN = "da02a0d38671bb6cb2b87ee3a4d0f559276d9ef4e784f0a090746eb42f5339dc"
ARRAY = "852a413b09611afb7e2e6ace7e5fdd025b4eda5daeecdcd848c51f989a187383"
UNIT = 1_000_000


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def encoded(obj):
    return (json.dumps(obj, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def data():
    raw = (HERE.parent / "two_images/array.json").read_bytes()
    need(hashlib.sha256(raw).hexdigest() == ARRAY, "original certificate")
    plan = (HERE / "plan.md").read_bytes()
    need(hashlib.sha256(plan).hexdigest() == PLAN, "request")
    doc = json.loads(raw)
    need(doc["field"] == "ABSTAIN" and doc["confirmed_sites"] == 0, "scope")
    need(doc["credited_core_mm"] == UNIT, "signal core")
    need(doc["primary_translation_mm"] == [-UNIT, UNIT], "path shift")
    return doc


def quadrature(grid, a, b):
    """Integrate the piecewise-linear density at knots and station boundaries."""

    def overlap(z):
        return max(0, min(b, z + UNIT) - max(a, z - UNIT))

    edges = {x + s * UNIT for x in (a, b) for s in (-1, 1)}
    for p in grid:
        for side in (-1, 1):
            z = UNIT * (p + side)
            if a - UNIT < z < b + UNIT:
                edges.add(z)
    result = []
    for left, right in pairwise(sorted(edges)):
        mask = sum(
            1 << j
            for j, p in enumerate(grid)
            if abs(2 * UNIT * p - left - right) < 2 * UNIT
        )
        weight = (overlap(left) + overlap(right)) * (right - left)
        need(weight > 0, "empty support cell")
        result.append((mask, weight, right - left))
    need(sum(w for _, w, _ in result) == 4 * UNIT * (b - a), "trapezoid area")
    return result


def positions(grid, bits):
    return [p for j, p in enumerate(grid) if bits >> j & 1]


def encode(grid, offsets):
    need(
        type(offsets) is list
        and all(type(p) is int and p in grid for p in offsets)
        and offsets == sorted(set(offsets)),
        "invalid positions",
    )
    return sum(1 << grid.index(p) for p in offsets)


def geometry(grid, bands):
    cells = [quadrature(grid, *ab) for ab in bands]
    digest = hashlib.sha256()
    table = []
    for mask in range(1 << len(grid)):
        hit, missed = [], []
        two = Q()
        for pieces in cells:
            area = once = twice = gap = 0
            for group, mass, length in pieces:
                n = (group & mask).bit_count()
                area += mass
                if n == 0:
                    gap += length
                else:
                    once += mass
                if n >= 2:
                    twice += mass
            hit.append(Q(once, area))
            two += Q(twice, 2 * area)
            missed.append(gap)
        mean = sum(hit) / 2
        upper = 100 if any(missed) else 4
        fields = [mask, *hit, mean, two, *missed, upper]
        digest.update((",".join(map(str, fields)) + "\n").encode("ascii"))
        table.append(
            {
                "positions_km": positions(grid, mask),
                "mode_hit": list(map(str, hit)),
                "mean_hit": str(mean),
                "mean_two": str(two),
                "simulated_upper_percent": upper,
            }
        )
    return table, digest.hexdigest()


def enumerate_repairs(full):
    """For each lost set, visit every possible subset of working stations.

    The zero-cost cases are precisely complete geometries. Exhaustively try
    every legal next addition. Larger subsets have already been visited.
    255 represents an impossible repair.
    """
    digest = hashlib.sha256()
    m = len(full) - 1
    counts = [0] * 256
    costs = bytearray(len(full))
    for blocked in range(m + 1):
        allowed = m ^ blocked
        active = allowed
        stream = bytearray()
        while True:
            if full[active]:
                best = 0
            else:
                best = 255
                unused = allowed ^ active
                while unused:
                    bit = unused & -unused
                    best = min(best, 1 + costs[active | bit])
                    unused ^= bit
            costs[active] = best
            counts[best] += 1
            stream.append(best)
            if not active:
                break
            active = (active - 1) & allowed
        digest.update(stream)
    need(sum(counts) == 3 ** m.bit_count(), "state count")
    return digest.hexdigest(), {
        str(n) if n < 255 else "impossible": c for n, c in enumerate(counts) if c
    }


def solutions(grid, mask, lost, full):
    available = [j for j, p in enumerate(grid) if p != lost and not mask >> j & 1]
    for n in range(3):
        choices = []
        for group in combinations(available, n):
            insert = sum(1 << x for x in group)
            if full[mask | insert]:
                choices.append(insert)
        if choices:
            return choices
    raise ValueError("no two-reserve repair")


def audit_report(doc, raw):
    result = json.loads(raw)
    bands = doc["design_outer_mm"]
    grid = [
        x
        for x in range(-120, 121)
        if any(
            (x + 1) * UNIT > a - UNIT and (x - 1) * UNIT < b + UNIT for a, b in bands
        )
    ]
    need(
        len(grid) == 13 and all(-119 * UNIT < a < b < 119 * UNIT for a, b in bands),
        "grid limits",
    )
    table, sha = geometry(grid, bands)
    full = [x["simulated_upper_percent"] == 4 for x in table]
    options = {}
    counts = Counter()
    for initial, ok in enumerate(full):
        n = initial.bit_count()
        if not ok:
            counts[n, "gap"] += 1
            continue
        choices = {
            p: solutions(grid, initial ^ (1 << grid.index(p)), p, full)
            for p in positions(grid, initial)
        }
        r = max(vals[0].bit_count() for vals in choices.values())
        counts[n, str(r)] += 1
        options[initial] = (r, choices)

    def checked(mask, record):
        expected = {"initial": table[mask], "reserves_needed": None, "response": []}
        if mask in options:
            required, choices = options[mask]
            expected["reserves_needed"] = required
            for p, line in zip(sorted(choices), record["response"], strict=True):
                bits = encode(grid, line["activate_km"])
                need(bits in choices[p], "non-minimum or impossible repair")
                expected["response"].append(
                    {"lost_km": p, "activate_km": positions(grid, bits)}
                )
        return expected

    rows = []
    for r, row in zip(range(3), result["frontier"], strict=True):
        eligible = [
            mask for mask, (need_count, _) in options.items() if need_count <= r
        ]
        n = min(mask.bit_count() for mask in eligible)
        opt = [mask for mask in eligible if mask.bit_count() == n]
        winner = min(opt, key=lambda m: (-Q(table[m]["mean_two"]), positions(grid, m)))
        rows.append(
            {
                "maximum_reserves": r,
                "minimum_active": n,
                "minimizing_layouts": len(opt),
                "instruments_including_reserves": n + r,
                **checked(winner, row),
            }
        )
    hist = [
        {"active": n, **{k: counts[n, k] for k in ("gap", "0", "1", "2")}}
        for n in range(14)
    ]
    reference = {}
    for key, item in doc["budgets"]["6"].items():
        m = encode(grid, item["positions_km"])
        need(item == table[m], "reference mismatch")
        reference[key] = checked(m, result["budget_six"][key])
    sensitivity = check_continuous(doc, result["sensitivity"])
    expected = {
        "schema": "signed-offset-reserves-1",
        "inputs": {"plan.md": PLAN, "../two_images/array.json": ARRAY},
        "evidence": "conditional simulated offsets",
        "field": "ABSTAIN",
        "exclusions": [],
        "confirmed_sites": 0,
        "grid_km": grid,
        "integer_subsets": len(table),
        "frontier": rows,
        "layouts_by_minimum_reserves": hist,
        "budget_six": reference,
        "sensitivity": sensitivity,
    }
    need(encoded(expected) == raw, "certificate differs")
    repair, dist = enumerate_repairs(full)
    return {
        "field": "ABSTAIN",
        "states": 3 ** len(grid),
        "layouts": len(table),
        "reserves_sha256": hashlib.sha256(raw).hexdigest(),
        "scores_sha256": sha,
        "repair_bytes_sha256": repair,
        "minimum_insertions": dist,
    }


def check_continuous(doc, record):
    points = record["separated_points_mm"]
    flat = []
    for (a, b), group in zip(doc["true_component_inner_mm"], points, strict=True):
        need(
            len(group) == 3
            and all(type(x) is int and a - UNIT <= x <= b + UNIT for x in group),
            "witness outside the reachable domain",
        )
        flat.extend(group)
    need(all(b - a > 2 * UNIT for a, b in pairwise(sorted(flat))), "packing")
    covers = record["two_disjoint_covers_mm"]
    sites = [x for layout in covers for x in layout]
    need(
        len(covers) == 2 and len(set(sites)) == len(sites) == 2 * len(flat),
        "independent sites",
    )
    need(
        all(type(t) is int and t % (UNIT // 2) == 0 for t in sites), "not on half grid"
    )
    for layout in covers:
        for a, b in doc["design_outer_mm"]:
            edge = a - UNIT
            for x in sorted(layout):
                if x - UNIT <= edge:
                    edge = max(edge, x + UNIT)
            need(edge >= b + UNIT, "gap in individual half-grid cover")
    return {
        "separated_points_mm": points,
        "two_disjoint_covers_mm": covers,
        "minimum_no_warning_half_km_and_continuous": len(sites),
    }


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        "--record", action="store_true", help="create browser check digests once"
    )
    out = HERE / "audit.json"
    args = cli.parse_args()
    result = audit_report(data(), (HERE / "reserves.json").read_bytes())
    if args.record:
        with out.open("xb") as f:
            f.write(encoded(result))
    need(out.read_bytes() == encoded(result), "oracle digest mismatch")
    print(
        result["layouts"],
        "subsets and",
        result["states"],
        "active / available / lost states.",
    )
    print("Minimum additional positions", result["minimum_insertions"])
    print("No physical evidence. ABSTAIN.")


if __name__ == "__main__":
    main()
