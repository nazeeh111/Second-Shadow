"""Stand-alone checker of the uniform-array sensitivity certificate. Use -IB."""

import hashlib
import json
from fractions import Fraction as Q
from functools import lru_cache
from itertools import combinations, pairwise
from pathlib import Path

HERE = Path(__file__).resolve().parent
UN = 1_000_000
PINS = {
    "spacing-plan.md": "fd0bfe97ea5043da36accbbbe8dffcae6e0f559d5ee7418a253b1c766cef620d",
    "array.json": "852a413b09611afb7e2e6ace7e5fdd025b4eda5daeecdcd848c51f989a187383",
    "certificate.json": "39fab2010d96f5bd91e4783a646adb48a2f89b24543774b28cac8da1d3025b81",
}


def need(ok, why):
    if not ok:
        raise ValueError(why)


def trusted(path):
    raw = path.read_bytes()
    need(hashlib.sha256(raw).hexdigest() == PINS[path.name], "source changed")
    return raw


def raw_json(obj):
    return (json.dumps(obj, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


@lru_cache(maxsize=2048)
def weights(a, b, points):
    # Rebuild both levels of coverage from breakpoints. Work on continuous
    # positions in mm, including fractions of a mm. Density is proportional
    # to intersection length between [a,b] and the moving shift interval.
    def height(x):
        return min(b, x + UN) - max(a, x - UN)

    cuts = {x + sign * UN for x in (a, b) for sign in (-1, 1)}
    for p in points:
        for x in (p - UN, p + UN):
            if a - UN < x < b + UN:
                cuts.add(x)
    mass = [Q(0), Q(0), Q(0)]
    for x, y in pairwise(sorted(cuts)):
        n = sum(abs(x + y - 2 * p) < 2 * UN for p in points)
        mass[min(n, 2)] += (height(y) + height(x)) * (y - x)
    denom = 4 * UN * (b - a)
    need(sum(mass) == denom and min(mass) >= 0, "integral")
    return Q(mass[1] + mass[2], denom), Q(mass[2], denom)


def integrate(bands, points):
    a, b = tuple(
        weights(low, high, tuple(p for p in points if low - 2 * UN < p < high + 2 * UN))
        for low, high in bands
    )
    both = (a[1] + b[1]) / 2
    return min(a[0], b[0]), (a[0] + b[0]) / 2, both, [str(a[0]), str(b[0])]


def record(layout, score):
    low, avg, two, parts = score
    return {
        "positions_km": list(layout),
        "mode_hit": parts,
        "mean_hit": str(avg),
        "mean_two": str(two),
        "simulated_upper_percent": 4 if low == 1 else 100,
    }


def solve(n, domain, bands):
    # The extremal sites and budget determine the whole progression.
    grid = set(domain)
    tables = {}
    for x, y in combinations(sorted(grid), 2):
        step, rem = divmod(y - x, n - 1)
        if rem:
            continue
        loc = tuple(range(x, y + 1, step))
        if set(loc) <= grid:
            tables[loc] = integrate(bands, tuple(t * UN for t in loc))
    out = {"eligible": len(tables)}
    for name, perm in (("uniform", (0, 1, 2)), ("uniform_mean", (1, 2, 0))):
        ranks = {loc: tuple(stats[i] for i in perm) for loc, stats in tables.items()}
        best = max(ranks.values())
        ties = [loc for loc, rank in ranks.items() if rank == best]
        loc = min(ties)
        initial = [r for r in ranks.values() if r[0] == best[0]]
        out[name] = {
            "first_ties": len(initial),
            "second_ties": sum(r[1] == best[1] for r in initial),
            "ties": len(ties),
            "array": record(loc, tables[loc]),
        }
    return out


def relaxed(n, bands, grid):
    (a, b), (c, d) = bands
    width = max(b - a, d - c) + 4 * UN
    least = Q(c - b - 4 * UN, n - 1)
    need(least > width, "two useful positions in one band possible")
    # A single hit interval of fixed width is optimal centered on the
    # symmetric, nondecreasing-then-nonincreasing trapezoid. Check the
    # trapezoid ordering and integrate the simultaneous centered solution.
    for x, y in bands:
        knots = (x - UN, x + UN, y - UN, y + UN)
        need(all(r > s for s, r in pairwise(knots)), "unexpected density shape")
    points = tuple(
        Q((a + b) * (n - 1 - j) + (c + d) * j, 2 * (n - 1)) for j in range(n)
    )
    need(grid[0] * UN <= points[0] < points[-1] <= grid[-1] * UN, "extent")
    low, avg, two, parts = integrate(bands, points)
    need(
        Q(1, 2) < low <= avg < 1 and two == 0,
        "cannot dominate every single-band placement",
    )
    return {
        "min_step_to_touch_both_mm": str(least),
        "max_useful_width_mm": width,
        "progression_mm": list(map(str, points)),
        "mode_hit": parts,
        "mean_hit": str(avg),
        "mean_two": str(two),
        "simulated_upper_percent": 100,
    }


def covers(bands, loc):
    for a, b in bands:
        edge = a - UN
        for p in loc:
            if p - UN <= edge:
                edge = max(edge, p + UN)
        if edge < b + UN:
            return False
    return True


def threshold(doc, grid, claims):
    outer = doc["design_outer_mm"]
    inner = doc["true_component_inner_mm"]
    first = inner[0][0] - UN
    last = inner[1][1] + UN
    need(each_long_enough(inner) and first < -51 * UN < -31 * UN < last, "extent")
    # For spacing over 2 km a single-cover component is no longer than
    # 2 km. For spacing over 1 km all two-cover components have length
    # strictly less than 1 km. Neither can contain even one full band.
    allowed = set(grid)
    ret = {}
    for name, k in (("intact", 1), ("one_loss", 2)):
        step_max = 2 * UN // k
        # Check infeasibility for the given incomplete grid even before
        # enforcing multiplicity, by trying every maximal arithmetic run.
        for step in range(1, step_max // UN + 1):
            for x in grid:
                if x - step in allowed:
                    continue
                run = []
                while x in allowed:
                    run.append(x * UN)
                    x += step
                need(not covers(inner, run), "allowed progression")
        item = {
            "required_multiplicity": k,
            "maximum_step_mm": step_max,
            "original": None,
        }
        for mode in ("dense", "real"):
            p = claims[name][mode]
            n, start, step = p["minimum"], p["start_mm"], p["step_mm"]
            need(
                all(type(x) is int for x in (n, start, step))
                and 2 * k <= n <= 500
                and 0 < step <= step_max,
                "bad witness",
            )
            loc = [start + i * step for i in range(n)]
            need(grid[0] * UN <= loc[0] < loc[-1] <= grid[-1] * UN, "grid limits")
            need(covers(outer, loc), "initial gap")
            if k == 2:
                need(
                    all(covers(outer, loc[:i] + loc[i + 1 :]) for i in range(n)),
                    "loss gap",
                )
            # The k-th from the left and k-th from the right must reach
            # the extreme attainable centers. With any shorter array the
            # distance between them cannot bridge the required span.
            if mode == "real":
                need((n - 2 * k) * step_max < last - first - 2 * UN, "lower bound")
            else:
                need(all(x % UN == 0 for x in loc), "fractional site")
                # Independently rule out n-1 at every start and legal step.
                for v in range(grid[0], grid[-1] + 1):
                    for jump in range(1, step_max // UN + 1):
                        left = (v + (k - 1) * jump) * UN
                        right = (v + (n - 1 - k) * jump) * UN
                        need(left > first + UN or right < last - UN, "integer size gap")
            item[mode] = {
                "minimum": n,
                "start_mm": start,
                "step_mm": step,
                "end_mm": loc[-1],
            }
        ret[name] = item
    return ret


def each_long_enough(bands):
    return len(bands) == 2 and all(a < b for a, b in bands)


def verify(raw):
    trusted(HERE / "spacing-plan.md")
    doc = json.loads(trusted(HERE.parent / "two_images/array.json"))
    grid = json.loads(trusted(HERE.parents[2] / "certificate.json"))["hypothetical"][
        "grid"
    ]
    need(
        doc["field"] == "ABSTAIN"
        and doc["confirmed_sites"] == 0
        and doc["primary_translation_mm"] == [-UN, UN]
        and doc["credited_core_mm"] == UN,
        "invalid source or scope",
    )
    need(len(grid) == 28 and grid == sorted(set(grid)), "grid")
    data = json.loads(raw)
    minima = threshold(doc, grid, data["minimum"])
    bands = doc["design_outer_mm"]
    results = {}
    for n in (5, 6):
        original = solve(n, grid, bands)
        controls = {}
        for k, item in doc["budgets"][str(n)].items():
            if k in ("uniform", "uniform_mean"):
                need(item == original[k]["array"], "prior scores")
            else:
                loc = item["positions_km"]
                hit = integrate(bands, tuple(p * UN for p in loc))
                need(
                    record(loc, hit) == item and len(loc) == len(set(loc)) == n,
                    "matched costs",
                )
                controls[k] = item
        results[str(n)] = {
            "original": original,
            "dense": solve(n, range(grid[0], grid[-1] + 1), bands),
            "real": relaxed(n, bands, grid),
            "free_controls": controls,
        }
    expect = {
        "field": "ABSTAIN",
        "exclusions": [],
        "confirmed_sites": 0,
        "assumptions": "two synthetic alternatives, integer or ideal uniform controls",
        "pins": PINS,
        "candidate_grid_km": grid,
        "budgets": results,
        "minimum": minima,
    }
    need(raw_json(expect) == raw, "inconsistent equal-pitch certificate")
    return sum(
        row[k]["eligible"] for row in results.values() for k in ("dense", "original")
    )


if __name__ == "__main__":
    count = verify((HERE / "spacing.json").read_bytes())
    print(
        count,
        "grid progressions, two real optima and both loss conditions verified. ABSTAIN.",
    )
