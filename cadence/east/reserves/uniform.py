"""Optimize true equal-pitch controls on the original, dense and continuous domains."""

import argparse
import hashlib
import json
from fractions import Fraction as Q
from math import ceil

from ..two_images.array import MM, Coverage
from . import study as s

PLAN = "fd0bfe97ea5043da36accbbbe8dffcae6e0f559d5ee7418a253b1c766cef620d"
GRID = "39fab2010d96f5bd91e4783a646adb48a2f89b24543774b28cac8da1d3025b81"


def integer(model, n):
    available = frozenset(model.grid)
    winners = {}
    head = {"uniform": [], "uniform_mean": []}
    count = 0
    for pitch in range(1, (model.grid[-1] - model.grid[0]) // (n - 1) + 1):
        for start in model.grid:
            array = tuple(range(start, start + n * pitch, pitch))
            if not available.issuperset(array):
                continue
            count += 1
            h, two, complete = model.stats(array)
            s.require(not complete, "an unexpectedly complete control")
            for method, key in (
                ("uniform", (min(h), sum(h), two)),
                ("uniform_mean", (sum(h), two, min(h))),
            ):
                head[method].append(key[:2])
                if method not in winners or key > winners[method][0]:
                    winners[method] = (key, array, 1)
                elif key == winners[method][0]:
                    _, best, ties = winners[method]
                    winners[method] = (key, min(array, best), ties + 1)
    s.require(count and len(winners) == 2, "no progressions")
    return {
        "eligible": count,
        **{
            k: {
                "first_ties": sum(pair[0] == rank[0] for pair in head[k]),
                "second_ties": head[k].count(rank[:2]),
                "ties": ties,
                "array": model.record(best),
            }
            for k, (rank, best, ties) in winners.items()
        },
    }


def continuous(bands, n, box):
    # Any useful telescope on either band must lie in its interval padded
    # for both translation and signal radius. Even the minimum step between
    # two such bands rules out two useful telescopes for either one.
    reach = [(a - 2 * MM, b + 2 * MM) for a, b in bands]
    min_step = Q(reach[1][0] - reach[0][1], n - 1)
    span = max(b - a for a, b in reach)
    s.require(min_step > span, "extra useful station possible")
    center = [Q(a + b, 2) for a, b in bands]
    step = Q(center[1] - center[0], n - 1)
    # The symmetric unimodal convolution is maximized by this centered
    # interval. Conditional on displacement u, the missed shift mass is
    # |u|/(2*MM), without truncation for these widths.
    hit = [1 - Q(b - a, 8 * MM) for a, b in bands]
    s.require(all(2 * MM < b - a < 4 * MM for a, b in bands), "band geometry")
    s.require(
        min(hit) > Q(1, 2) and box[0] * MM <= center[0] < center[1] <= box[-1] * MM,
        "one-band design or bounds",
    )
    return {
        "min_step_to_touch_both_mm": str(min_step),
        "max_useful_width_mm": span,
        "progression_mm": [str(center[0] + j * step) for j in range(n)],
        "mode_hit": list(map(str, hit)),
        "mean_hit": str(sum(hit) / 2),
        "mean_two": "0",
        "simulated_upper_percent": 100,
    }


def sizes(bounds, menu):
    # Use attainable inner endpoints for necessity and outer enclosures
    # for construction. Check every bound with the independent reader too.
    inside = bounds["true_component_inner_mm"]
    outside = bounds["design_outer_mm"]
    left, right = inside[0][0] - MM, inside[1][1] + MM
    low, high = outside[0][0] - MM, outside[1][1] + MM
    answer = {}
    for k in (1, 2):
        step = 2 * MM // k
        lower = ceil(Q(right - left - 2 * MM, step)) + 2 * k - 1
        delta = ceil(Q(right - MM, MM)) - ((left + MM) // MM)
        integer_lower = ceil(Q(delta * MM, step)) + 2 * k - 1
        witnesses = {}
        for mode, count, spacing in (
            ("real", lower, MM // 2),
            ("dense", integer_lower, MM),
        ):
            start = ((low + MM) // spacing) * spacing - (k - 1) * step
            end = start + (count - 1) * step
            s.require(
                start + (k - 1) * step - MM <= low
                and end - (k - 1) * step + MM >= high,
                "span",
            )
            s.require(menu[0] * MM <= start < end <= menu[-1] * MM, "domain")
            witnesses[mode] = {
                "minimum": count,
                "start_mm": start,
                "step_mm": step,
                "end_mm": end,
            }
        answer["one_loss" if k == 2 else "intact"] = {
            "required_multiplicity": k,
            "maximum_step_mm": step,
            "original": None,
            **witnesses,
        }
    return answer


def build():
    s.verified(s.HERE / "spacing-plan.md", PLAN)
    prior = s.verified(s.HERE.parents[2] / "certificate.json", GRID)
    doc = s.source()
    menu = json.loads(prior)["hypothetical"]["grid"]
    s.require(menu == sorted(set(menu)) and len(menu) == 28, "original list")
    dense = range(menu[0], menu[-1] + 1)
    bands = doc["design_outer_mm"]
    models = {"original": Coverage(menu, bands), "dense": Coverage(dense, bands)}
    results = {}
    for n in (5, 6):
        row = {k: integer(model, n) for k, model in models.items()}
        old = doc["budgets"][str(n)]
        for method in ("uniform", "uniform_mean"):
            s.require(
                row["original"][method]["array"] == old[method], "earlier control"
            )
        row["real"] = continuous(bands, n, menu)
        row["free_controls"] = {}
        for name in ("minimax", "detection_first", "Arrokoth_adaptation"):
            entry = old[name]
            s.require(
                models["original"].record(entry["positions_km"]) == entry, "old control"
            )
            row["free_controls"][name] = entry
        results[str(n)] = row
    # A complete arithmetic progression would have step 1 or 2, which
    # cannot cross the longest hole in the submitted candidate list.
    s.require(
        -51 in menu and -31 in menu and not set(menu).intersection(range(-50, -31)),
        "grid obstruction",
    )
    return {
        "field": "ABSTAIN",
        "exclusions": [],
        "confirmed_sites": 0,
        "assumptions": "two synthetic alternatives, integer or ideal uniform controls",
        "pins": {
            "spacing-plan.md": PLAN,
            "array.json": s.PARENT,
            "certificate.json": GRID,
        },
        "candidate_grid_km": menu,
        "budgets": results,
        "minimum": sizes(doc, menu),
    }


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--record", action="store_true")
    args = cli.parse_args()
    doc = build()
    raw = s.encoded(doc)
    path = s.HERE / "spacing.json"
    if args.record:
        with path.open("xb") as f:
            f.write(raw)
    s.require(raw == path.read_bytes(), "spacing certificate differs")
    print("Exact uniform controls", hashlib.sha256(raw).hexdigest())
    for n, row in doc["budgets"].items():
        for k in ("original", "dense"):
            for name in ("uniform", "uniform_mean"):
                record = row[k][name]
                print(
                    n,
                    k,
                    name,
                    row[k]["eligible"],
                    record["ties"],
                    record["array"]["positions_km"],
                    record["array"]["mean_hit"],
                )
        print(n, "continuous", row["real"]["mean_hit"])
    print("Uniform minima. Simulation only. Field ABSTAIN.")
    print(json.dumps(doc["minimum"], sort_keys=True))


if __name__ == "__main__":
    main()
