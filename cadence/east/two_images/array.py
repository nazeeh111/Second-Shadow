"""Exact placements for the two hypothetical signed reductions. No geographic positions."""

import argparse
import json
from fractions import Fraction as Q
from itertools import combinations
from math import ceil, lcm

from . import signed
from .check import HERE, inputs, require, sha

MM = signed.MM


def cells(bands):
    return [
        (i, x)
        for i, (a, b) in enumerate(bands)
        for x in range(a // MM - 1, (b + MM - 1) // MM + 1)
    ]


def integral(z, a, b):
    # CDF numerator of a uniform displacement plus one uniform primary shift.
    def square(x):
        return max(0, x) ** 2

    return (
        square(z - a + MM)
        - square(z - a - MM)
        - square(z - b + MM)
        + square(z - b - MM)
    )


def structured(grid, n):
    allowed = set(grid)
    for a, b in combinations(grid, 2):
        pitch = b - a
        regular = tuple(a + pitch * i for i in range(n))
        if allowed.issuperset(regular):
            yield True, regular
        if pitch % 2:
            continue
        left = regular[: n // 2]
        if not allowed.issuperset(left):
            continue
        for start in grid:
            if (start - a) % pitch != pitch // 2:
                continue
            right = tuple(start + pitch * i for i in range(n - n // 2))
            if allowed.issuperset(right):
                yield False, tuple(sorted(left + right))


class Coverage:
    def __init__(self, grid, bands):
        self.grid = tuple(grid)
        self.bands = bands
        self.cells = cells(bands)
        self.weights = []
        self.masks = {pos: 0 for pos in self.grid}
        self.full = (1 << len(self.cells)) - 1
        denom = [4 * MM * (b - a) for a, b in bands]
        self.scale = lcm(*denom)
        for j, (i, x) in enumerate(self.cells):
            a, b = bands[i]
            w = integral((x + 1) * MM, a, b) - integral(x * MM, a, b)
            require(w > 0, "empty cell")
            self.weights.append((i, w * (self.scale // denom[i])))
            for pos in (x, x + 1):
                require(pos in self.grid, "incomplete placement grid")
                self.masks[pos] |= 1 << j
        self.scores = {}
        require(self.mass(self.full) == (self.scale, self.scale), "comparison measure")

    def mass(self, mask):
        if mask not in self.scores:
            result = [0, 0]
            for j, (i, w) in enumerate(self.weights):
                if mask >> j & 1:
                    result[i] += w
            self.scores[mask] = tuple(result)
        return self.scores[mask]

    def stats(self, layout):
        require(len(set(layout)) == len(layout), "repeated position")
        one = two = 0
        for pos in layout:
            m = self.masks[pos]
            two |= m & one
            one |= m
        hits = self.mass(one)
        return hits, sum(self.mass(two)), one == self.full

    def record(self, layout):
        hits, two, complete = self.stats(layout)
        return {
            "positions_km": list(layout),
            "mode_hit": [str(Q(h, self.scale)) for h in hits],
            "mean_hit": str(Q(sum(hits), 2 * self.scale)),
            "mean_two": str(Q(two, 2 * self.scale)),
            "simulated_upper_percent": 4 if complete else 100,
        }

    def optimize(self, n):
        best = {}

        def consider(name, layout):
            hits, two, _ = self.stats(layout)
            score = (
                (min(hits), sum(hits), two)
                if name in ("minimax", "uniform")
                else (sum(hits), two, min(hits))
            )
            if (
                name not in best
                or score > best[name][0]
                or (score == best[name][0] and layout < best[name][1])
            ):
                best[name] = (score, layout)

        useful = [y for y in self.grid if self.masks[y]]
        # For unrestricted choices a zero-gain point can always be replaced
        # by a distinct unused useful one without reducing either objective.
        for candidate in combinations(useful, n):
            consider("minimax", candidate)
            consider("detection_first", candidate)
        for regular, candidate in structured(self.grid, n):
            if regular:
                consider("uniform", candidate)
                consider("uniform_mean", candidate)
            consider("Arrokoth_adaptation", candidate)
        return {name: self.record(x) for name, (_, x) in best.items()}

    def losses(self, layout):
        result = []
        for p in layout:
            survivors = tuple(s for s in layout if s != p)
            missing = []
            for i, x in self.cells:
                if x in survivors or x + 1 in survivors:
                    continue
                a, b = self.bands[i]
                # Positive length parts of missed cells. Endpoints may be covered.
                missing.append([i, max(x * MM, a - MM), min((x + 1) * MM, b + MM)])
            repairs = [
                s
                for s in self.grid
                if s not in layout and self.stats((*survivors, s))[2]
            ]
            result.append(
                {
                    "lost_km": p,
                    "distinct_replacements_km": repairs,
                    "gap_cells_mm": missing,
                    "after": self.record(survivors),
                }
            )
        return result

    def grid_minimum(self):
        selected = []
        for _, x in self.cells:
            if x not in selected and x + 1 not in selected:
                selected.append(x + 1)
        return selected


def build():
    h = inputs()["certificate.json"]["hypothetical"]
    raw = (HERE / "signed.json").read_bytes()
    doc = signed.build()
    require(
        raw == (json.dumps(doc, sort_keys=True, indent=2) + "\n").encode(),
        "signed proof changed",
    )
    restricted = doc["restricted"]["alternatives"]
    outer = [s["outer_mm"] for s in restricted]
    inner = [s["inner_mm"] for s in restricted]
    require(outer[1][0] - outer[0][1] > 4 * MM, "one core could touch both modes")
    # A length bound is necessary even with continuously selectable centers.
    lower = sum(ceil(Q(b - a + 2 * MM, 2 * MM)) for a, b in inner)
    model = Coverage(h["grid"], outer)
    n = len(model.grid_minimum())
    require(lower <= n and model.stats(model.grid_minimum())[2], "bad greedy cover")
    choices = {str(k): model.optimize(k) for k in (n - 1, n)}
    chosen = choices[str(n)]["minimax"]
    require(
        chosen["simulated_upper_percent"] == 4
        and choices[str(n - 1)]["minimax"]["simulated_upper_percent"] == 100,
        "budget error",
    )
    layout = chosen["positions_km"]
    # The only two possible integer stations covering an interior point
    # in (x,x+1) are x and x+1. To survive any one omission, both are forced.
    robust = sorted(p for p, v in model.masks.items() if v)
    require(
        all(model.stats([y for y in robust if y != p])[2] for p in robust),
        "omission check",
    )
    original = Coverage(h["grid"], [[-91 * MM, -85 * MM], [65 * MM, 73 * MM]])
    require(
        len(original.grid_minimum()) == len(h["layout"]) == 9
        and original.stats(h["layout"])[2],
        "old design changed",
    )
    return {
        "source_sha256": sha(raw),
        "field": "ABSTAIN",
        "decision_limit_percent": 5,
        "evidence": "conditional, simulated integer offsets",
        "confirmed_sites": 0,
        "true_component_inner_mm": inner,
        "design_outer_mm": outer,
        "primary_translation_mm": [-MM, MM],
        "credited_core_mm": MM,
        "continuous_lower": lower,
        "integer_upper": n,
        "unresolved_gap": n - lower,
        "budgets": choices,
        "losses": model.losses(layout),
        "minimum_every_single_loss_km": robust,
        "old_domain": original.record(h["layout"]),
    }


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    act = cli.add_mutually_exclusive_group()
    act.add_argument("--record", action="store_true")
    act.add_argument(
        "--drop", type=int, help="remove one simulated offset from the minimum cover"
    )
    args = cli.parse_args()
    body = build()
    raw = (json.dumps(body, sort_keys=True, indent=2) + "\n").encode()
    out = HERE / "array.json"
    if args.record:
        with out.open("xb") as f:
            f.write(raw)
    require(out.read_bytes() == raw, "different layout certificate")
    if args.drop is not None:
        found = [item for item in body["losses"] if item["lost_km"] == args.drop]
        if not found:
            cli.error("choose a selected simulated offset")
        print(json.dumps(found[0], indent=2))
    else:
        print(
            "Minimum bracket",
            body["continuous_lower"],
            body["integer_upper"],
            "Single-loss grid",
            len(body["minimum_every_single_loss_km"]),
            sha(raw),
        )
    print("Simulated offsets only. Field decision ABSTAIN.")


if __name__ == "__main__":
    main()
