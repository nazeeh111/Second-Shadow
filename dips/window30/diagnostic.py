"""Describe matches at placements without prior alerts, after the registered run."""

import random
import json

from . import audit


def gap_chance(data, drawn):
    """Condition on the observed draw counts by quiet CTIO segment."""
    blocks = (626626, 659626)
    avoid_n, avoid_d = 1, 1
    detail = []
    grid = 324000001
    for key in blocks:
        row = data["windows"][str(key)]["screen"]["fractions_by_denominator"]["2"]
        holes = row["samples"]["125000"]["gaps"]
        # Count integer centers. A singleton endpoint shared by two open
        # intervals remains covered. Cross-check by counting covered integers.
        count = sum(b - a - 1 + left + right for a, b, left, right in holes)
        prev, inside = 3000000, 0
        for a, b, left, right in holes:
            inside += a - prev + 1 - left
            prev = b + right
        if count + inside + 327000000 - prev + 1 != grid:
            raise ValueError("integer population")
        samples = [x for b, x, _ in drawn if b == key]
        hits = sum(audit.missing(holes, x) for x in samples)
        detail.append([key, len(samples), len(holes), count, hits])
        avoid_n *= (grid - count) ** len(samples)
        avoid_d *= grid ** len(samples)
    return {"grid": grid, "rows": detail, "avoid_ppm_floor": avoid_n * 1000000 // avoid_d}


def diagnostic(source, data=None):
    if data is None:
        data = audit.decode((audit.HERE / f"{source}.json.z").read_bytes())
    audit.validate(data, source)
    windows = data["windows"]
    blocks = data["inputs"]["eligible"]
    rng = random.Random(audit.SOURCES[source][0])
    sites = [None] * len(blocks)
    drawn = []
    for i in range(1024):
        b = rng.choice(blocks)
        x = rng.randint(3000000, 327000000)
        prior = windows[str(b)]["screen"]["blank_tags_us"]
        near = any(abs(z - x) <= 100000 for z in prior)
        drawn.append((b, x, near))
        sites.extend((i, case) for case in range(len(audit.CASES)))
    rng.shuffle(sites)
    successes = [[] for _ in audit.CASES]
    for position, tags in zip(sites, data["answers"], strict=True):
        if position is None:
            continue
        i, case = position
        b, x, near = drawn[i]
        successes[case].append((b, near, any(abs(t - x) <= 100000 for t in tags)))
    stats = {}
    for key, yes, official in zip(audit.CASES, successes, data["results"], strict=True):
        if len(yes) != 1024 or sum(v for _, _, v in yes) != official["matched"]:
            raise ValueError("different injection scores")
        if sum(p for _, p, _ in yes) != official["blank_already_on_time"]:
            raise ValueError("different controls")
        for group, rows in (
            ("prior", [v for b, p, v in yes if p]),
            ("no_prior", [v for b, p, v in yes if not p]),
            ("quiet", [v for b, p, v in yes if not windows[str(b)]["screen"]["blank_tags_us"]]),
        ):
            stats.setdefault((key[-1], key[2], group), []).append((sum(rows), len(rows)))
    if any(len(v) != 4 or len({n for _, n in v}) != 1 for v in stats.values()):
        raise ValueError("inconsistent group sizes")
    return {
        "source": source,
        "grid_check": gap_chance(data, drawn) if source == "ctio" else None,
        "by_block": {str(b): sum(v[0] == b for v in drawn) for b in blocks},
        "by_condition": [
            [d, h, group, min(n), max(n), total]
            for (d, h, group), values in sorted(stats.items())
            for n in [[x for x, _ in values]]
            for total in [values[0][1]]
        ],
    }


if __name__ == "__main__":
    for source in ("ctio", "fgs"):
        print(json.dumps(diagnostic(source)))
