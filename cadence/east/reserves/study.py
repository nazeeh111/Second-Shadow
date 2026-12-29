"""Find minimum station commitments for two synthetic signed alternatives."""

import argparse
import hashlib
import json
from collections import Counter
from itertools import chain, combinations, pairwise
from pathlib import Path

from ..two_images.array import MM, Coverage

HERE = Path(__file__).resolve().parent
PLAN = "da02a0d38671bb6cb2b87ee3a4d0f559276d9ef4e784f0a090746eb42f5339dc"
PARENT = "852a413b09611afb7e2e6ace7e5fdd025b4eda5daeecdcd848c51f989a187383"
GRID = (*range(-91, -84), *range(67, 73))


def require(ok, message):
    if not ok:
        raise ValueError(message)


def verified(path, pin):
    raw = path.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == pin, path.name + " changed")
    return raw


def source():
    verified(HERE / "plan.md", PLAN)
    doc = json.loads(verified(HERE.parent / "two_images/array.json", PARENT))
    require(doc["minimum_every_single_loss_km"] == list(GRID), "wrong positions")
    require(doc["field"] == "ABSTAIN" and doc["confirmed_sites"] == 0, "scope")
    require(doc["primary_translation_mm"] == [-MM, MM], "translation")
    require(doc["credited_core_mm"] == MM, "radius")
    return doc


def checked(items):
    require(all(type(x) is int and x in GRID for x in items), "unsupported offset")
    require(len(set(items)) == len(items), "repeated offset")
    return frozenset(items)


def insertions(cells, active, lost):
    """Cover the first missing unit segment from the right, if possible."""
    now = set(active)
    extra = []
    for _, x in cells:
        if x in now or x + 1 in now:
            continue
        p = x + 1 if x + 1 not in lost else x
        if p in lost:
            return None
        now.add(p)
        extra.append(p)
    return extra


def gaps(model, active):
    parts = []
    for i, x in model.cells:
        if x in active or x + 1 in active:
            continue
        a, b = model.bands[i]
        left = max(x * MM, a - MM)
        right = min((x + 1) * MM, b + MM)
        if parts and parts[-1][0] == i and parts[-1][2] == left:
            parts[-1][2] = right
        else:
            parts.append([i, left, right])

    # Equality one km from a working center counts as covered.
    def missed(t):
        return all(abs(t - p * MM) > MM for p in active)

    return [
        {
            "band": i,
            "edges_mm": [a, b],
            "edge_uncovered": [missed(a), missed(b)],
            "length_mm": b - a,
        }
        for i, a, b in parts
    ]


def inspect(model, active, lost):
    now, blocked = checked(active), checked(lost)
    require(not now & blocked, "an active station cannot also be lost")
    extra = insertions(model.cells, now, blocked)
    missing = gaps(model, now)
    before = model.record(sorted(now))
    after = None if extra is None else model.record(sorted(now.union(extra)))
    require(bool(missing) == (before["simulated_upper_percent"] == 100), "gap")
    if after is not None:
        require(after["simulated_upper_percent"] == 4, "failed repair")
    return {
        "field": "ABSTAIN",
        "evidence": "simulated offsets only",
        "confirmed_sites": 0,
        "lost_km": sorted(blocked),
        "now": before,
        "uncovered": missing,
        "minimum_additions_km": extra,
        "if_ready_before_first_exposure": after,
    }


def profile(model, layout):
    stats = model.record(layout)
    repairs = []
    if stats["simulated_upper_percent"] == 4:
        for p in layout:
            alive = set(layout) - {p}
            insert = insertions(model.cells, alive, {p})
            require(insert is not None, "one lost offset cannot block a segment")
            require(model.stats(alive.union(insert))[2], "unrepaired segment")
            repairs.append({"lost_km": p, "activate_km": insert})
    return {
        "initial": stats,
        "reserves_needed": max((len(z["activate_km"]) for z in repairs), default=None),
        "response": repairs,
    }


def frontier(model):
    best = {}
    hist = Counter()
    for n in range(len(GRID) + 1):
        for active in combinations(GRID, n):
            _, two, complete = model.stats(active)
            if not complete:
                hist[n, "gap"] += 1
                continue
            result = profile(model, active)
            r = result["reserves_needed"]
            hist[n, str(r)] += 1
            for reserve in range(r, 3):
                rank = (n, -two, active)
                if reserve not in best or rank < best[reserve][0]:
                    best[reserve] = (rank, result)
    require(sum(hist.values()) == 2 ** len(GRID), "enumeration")
    rows = []
    for r in range(3):
        (n, _, _), outcome = best[r]
        count = sum(hist[n, str(i)] for i in range(r + 1))
        rows.append(
            {
                "maximum_reserves": r,
                "minimum_active": n,
                "instruments_including_reserves": n + r,
                "minimizing_layouts": count,
                **outcome,
            }
        )
    table = [
        {"active": n, **{k: hist[n, k] for k in ("gap", "0", "1", "2")}}
        for n in range(len(GRID) + 1)
    ]
    return rows, table


def sensitivity(doc):
    """An attainable packing lower bound and two disjoint covers."""
    points = [[a - MM, (a + b) // 2, b + MM] for a, b in doc["true_component_inner_mm"]]
    actual = list(chain.from_iterable(points))
    require(all(y - x > 2 * MM for x, y in pairwise(actual)), "packing")
    offsets = [-90, -88, -86, 67, 69, 71]
    sets = [[x * MM + shift for x in offsets] for shift in (0, MM // 2)]
    both = list(chain.from_iterable(sets))
    require(len(set(both)) == 2 * len(actual) == len(both), "count")
    for layout in sets:
        for i, (a, b) in enumerate(doc["design_outer_mm"]):
            x, y, z = layout[3 * i : 3 * i + 3]
            require(x <= a and z >= b and y - x == z - y == 2 * MM, "half grid")
    return {
        "separated_points_mm": points,
        "two_disjoint_covers_mm": sets,
        "minimum_no_warning_half_km_and_continuous": len(both),
    }


def build():
    doc = source()
    model = Coverage(GRID, doc["design_outer_mm"])
    choices, counts = frontier(model)
    references = {}
    for k, v in doc["budgets"]["6"].items():
        entry = profile(model, v["positions_km"])
        require(entry["initial"] == v, "original six-budget scores")
        references[k] = entry
    return {
        "schema": "signed-offset-reserves-1",
        "inputs": {"plan.md": PLAN, "../two_images/array.json": PARENT},
        "evidence": "conditional simulated offsets",
        "field": "ABSTAIN",
        "exclusions": [],
        "confirmed_sites": 0,
        "grid_km": list(GRID),
        "integer_subsets": 2 ** len(GRID),
        "frontier": choices,
        "layouts_by_minimum_reserves": counts,
        "budget_six": references,
        "sensitivity": sensitivity(doc),
    }


def encoded(obj):
    return (json.dumps(obj, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--record", action="store_true", help="create the study once")
    cli.add_argument(
        "--active", type=int, nargs="*", help="all current working offsets"
    )
    cli.add_argument("--lost", type=int, nargs="*", help="all unusable offsets")
    args = cli.parse_args()
    if args.active is not None or args.lost is not None:
        if args.record:
            cli.error("do not record a custom layout")
        doc = source()
        lost = args.lost or []
        active = args.active
        if active is None:
            active = [
                p
                for p in doc["budgets"]["6"]["minimax"]["positions_km"]
                if p not in lost
            ]
        try:
            record = inspect(Coverage(GRID, doc["design_outer_mm"]), active, lost)
        except ValueError as exc:
            cli.error(str(exc))
        print(encoded(record).decode(), end="")
        return
    result = build()
    path = HERE / "reserves.json"
    raw = encoded(result)
    if args.record:
        with path.open("xb") as f:
            f.write(raw)
    require(path.read_bytes() == raw, "result changed")
    for row in result["frontier"]:
        print(
            row["maximum_reserves"],
            "spares,",
            row["minimum_active"],
            "active,",
            row["minimizing_layouts"],
            "layouts.",
            row["initial"]["positions_km"],
        )
    print(
        "Conditional simulation only. Field ABSTAIN.", hashlib.sha256(raw).hexdigest()
    )


if __name__ == "__main__":
    main()
