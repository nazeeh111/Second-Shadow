"""Post-study sensitivity to a change of block probabilities, on the U16 recording."""

import argparse
import json
from fractions import Fraction as F
from pathlib import Path

from . import pairs, recount

ROOT = Path(__file__).resolve().parent
D = 1_000_000
TARGET = F(1, 20)
MAX_TV = F(1, 20)
TESTS = 2 * (87 + 6) * 2
FOCUS = "u16_palomar_508cm_2200nm_counts-v-time_occult"
need = pairs.check


def fraction(x):
    return [x.numerator, x.denominator]


def verified(k, n):
    endpoint = recount.lower(k, n, TESTS)
    if k:
        need(
            20 * TESTS * pairs.mass_bounds(k, endpoint, n)[1]
            <= pairs.SCALE
            < 20 * TESTS * pairs.mass_bounds(k, endpoint + 1, n)[0],
            "tail grid",
        )
    else:
        need(endpoint == 0, "zero endpoint")
    return endpoint


def interval(tally):
    n = tally["n"]
    misses = sum(
        tally.get(name, 0)
        for name in ("off_time_only", "quiet", "veto_first", "veto_second")
    )
    need(0 <= misses <= n and n > 0, "trial denominator")
    return {
        "n": n,
        "misses": misses,
        "lower_ppm": verified(misses, n),
        "upper_ppm": D - verified(n - misses, n),
    }


def box(cells):
    return [F(c["lower_ppm"], D) for c in cells], [F(c["upper_ppm"], D) for c in cells]


def worst(cost, tv):
    """Exact supremum over probability vectors within tv of uniform."""
    n = len(cost)
    need(isinstance(tv, F) and 0 <= tv <= 1 and n > 0, "variation")
    amount = min(tv, F(n - 1, n))
    total = sum(cost) / n
    best = max(cost)
    for x in sorted(cost):
        y = min(amount, F(1, n))
        total += y * (best - x)
        amount -= y
    need(amount == 0, "unassigned probability")
    return total


def band(cells, pooled, tv):
    lo, hi = box(cells)
    n = len(lo)
    a, b = F(pooled["lower_ppm"], D), F(pooled["upper_ppm"], D)
    need(sum(lo) <= n * b and sum(hi) >= n * a, "empty intersection")
    t = min(tv, F(n - 1, n))
    # Uniform plus replacement by all mass on a worst lower endpoint.
    z = t * n / (n - 1) if n > 1 else F(0)
    lower = max(a, worst(lo, tv), (1 - z) * a + z * max(lo))
    upper = min(worst(hi, tv), b + t * (max(hi) - min(lo)))
    need(0 <= lower <= upper <= 1, "outward envelope")
    return lower, upper


def extremizers(blocks, pooled):
    """Exhibit two risk vectors attaining the outer bounds for U16 up to 5% TV."""
    cells = [v for _, v in blocks]
    lo, hi = box(cells)
    n = len(cells)
    a, b = F(pooled["lower_ppm"], D), F(pooled["upper_ppm"], D)
    bad = [i for i, s in enumerate(cells) if s["misses"]]
    need(n == 48 and len(bad) == 1 and blocks[bad[0]][0] == 58, "specific U16 witness")
    i = bad[0]
    need(cells[i]["n"] == cells[i]["misses"] == 87 and hi[i] == 1, "registered misses")
    # W_lo = L_58(1/n+t) is attained when only this block can miss.
    need(sum(lo) == lo[i] and a <= sum(lo) / n <= b, "lower witness")
    # W_hi = b+t is attained when future weight can be moved from zeros
    # to a one. Keep ceil(n*MAX_TV) zero-donors and fill the mean budget.
    q = lo.copy()
    q[i] = F(1)
    amount = n * b - 1
    need(amount >= 0, "mean cap")
    for j in range(n):
        if i == j:
            continue
        use = min(amount, hi[j])
        q[j] = use
        amount -= use
    need(
        amount == 0 and sum(q) == n * b and F(q.count(0), n) >= MAX_TV,
        "upper witness donors",
    )
    need(all(x <= v <= y for x, v, y in zip(lo, q, hi, strict=True)), "bounds violated")
    left = TARGET - b
    right = TARGET / lo[i] - F(1, n)
    need(0 < left < right < MAX_TV, "crossing range")
    # The formulas are linear throughout this domain. Independently check
    # intersections, order-statistic knots and both endpoints.
    for t in (F(0), F(1, n), F(2, n), left, right, MAX_TV):
        actual = band(cells, pooled, t)
        need(
            actual == (worst(lo, t), worst(q, t)) == (lo[i] * (F(1, n) + t), b + t),
            "extremizers",
        )
    return {
        "max_tv": fraction(MAX_TV),
        "through_upper_at_5pct": fraction(left),
        "above_lower_exceeds_5pct": fraction(right),
        "minimizer": [fraction(x) for x in lo],
        "maximizer": [fraction(x) for x in q],
        "bad_block": 58,
        "bad_lower_ppm": cells[i]["lower_ppm"],
    }


def study():
    blocks = pairs.block_report()
    report = json.loads((ROOT / "results.json").read_bytes())
    raw = {}
    for k, rows in blocks["by_table"].items():
        raw[k] = {}
        for name in ("full", "half"):
            pooled = interval(report["tables"][k][name])
            entries = [(v["block"], interval(v[name])) for v in rows]
            cells = [x for _, x in entries]
            need(
                sum(v["misses"] for v in cells)
                == pooled["misses"]
                == pooled["n"] - report["tables"][k][name]["credited_either"],
                "pool",
            )
            grid = []
            for value in (0, 10000, 20000, 30000, 40000, 50000):
                limits = band(cells, pooled, F(value, D))
                grid.append([value, *map(fraction, limits)])
            item = {"pooled": pooled, "blocks": entries, "grid": grid}
            if k == FOCUS:
                item["exact"] = extremizers(entries, pooled)
            raw[k][name] = item
    need(len(raw) == 6 and raw[FOCUS]["full"] == raw[FOCUS]["half"], "focus")
    return {
        "protocol": "post-study, 95 percent simultaneous placement limits",
        "tails": TESTS,
        "field_credit": False,
        "physical_rate": None,
        "first": blocks["commitment"],
        "uncredited_localization": raw,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    mode = p.parse_args()
    result = study()
    payload = recount.render(result)
    dest = ROOT / "weights.json"
    if mode.write:
        with dest.open("xb") as f:
            f.write(payload)
    need(dest.read_bytes() == payload, "different checksum or interval")
    active = result["uncredited_localization"][FOCUS]["full"]
    proof = active["exact"]
    print(active["pooled"], proof["bad_lower_ppm"])
    for k in ("through_upper_at_5pct", "above_lower_exceeds_5pct"):
        print(k, F(*proof[k]), float(F(*proof[k])))
    print(
        "372 one-sided binomial limits independently checked. Post-study analysis, no field decision."
    )
