"""Second Shadow. Exact continuous interval optimization and a site-independent veto."""

import csv
import json
import math
from fractions import Fraction
from functools import lru_cache
from itertools import combinations

from geometry import base, event, generate, local

# km. An integer station covers the two adjacent open unit cells plus endpoints.
modes = ((-91, -85), (65, 73))
grid = sorted({*range(-92, -82), *range(64, 75), *range(-91, 70, 20)})
cells = [(j, x) for j, (a, b) in enumerate(modes) for x in range(a - 1, b + 1)]
masks = {
    y: sum(1 << i for i, (_, x) in enumerate(cells) if x <= y <= x + 1) for y in grid
}
full = (1 << len(cells)) - 1


def hidden(R, d, a, p):
    # Treat the reported decimal values as inputs. All omitted terms in
    # asin(x) are nonnegative. Avoid platform libm variation at the last bit.
    radius, diameter, axis, period = (Fraction(str(v)) for v in (R, d, a, p))
    x = max(0, (radius - diameter / 2) / axis)
    if x > Fraction(1, 4) or min(axis, period, diameter, radius) <= 0:
        raise ValueError("outside the frozen phase calculation domain")
    arc = sum(
        Fraction(math.comb(2 * k, k), 4**k * (2 * k + 1)) * x ** (2 * k + 1)
        for k in range(14)
    )
    f = 2 * arc / Fraction("3.141592653589793239") - 2 / (3 * period)
    lower = max(0, math.floor(f * 10**14)) / 10**14
    return dict(
        R=R,
        d=d,
        a=a,
        h=p,
        uniform_lower=lower if lower else 0,
        worst_lower=int(lower > 0),
    )


def veto():
    rows = {}
    for w in event["windows"]:
        for j in (4, 8):
            rows[f"GM{w[0]}.{j // 4}"] = hidden(
                event["primary_km"] / 2, w[j + 2], w[j], w[1]
            )
    g = json.loads((base / "gaia/scales.json").read_text())
    spec = json.loads((base / "dr4-protocol.json").read_text())
    for s in g["conditional_scales"]:
        for i, period in enumerate(spec["periods_h"]):
            key = f"DR4.{s['branch']}.{s['radius_convention']}.{i + 1}"
            j = int(s["branch"]) - 1
            k = spec["ratios"][j]
            R = spec["primary_radius_km"]
            if s["radius_convention"] == "area_equivalent":
                R /= math.hypot(1, k)
            rows[key] = hidden(
                R,
                2 * k * R,
                R * spec["relative_radii"][j],
                period,
            )
    return rows


@lru_cache(None)
def mass(mask):
    # 2x trapezoid area, common path U[-1,1] convolved with each uniform mode.
    w = [0, 0]
    for i, (j, x) in enumerate(cells):
        if mask >> i & 1:
            a, b = modes[j]
            w[j] += 1 if x in (a - 1, b) else 3 if x in (a, b - 1) else 4
    return tuple(w[j] / (4 * (b - a)) for j, (a, b) in enumerate(modes))


def score(ys):
    one = two = 0
    for y in ys:
        two |= one & masks[y]
        one |= masks[y]
    return one, mass(one), sum(mass(two)) / 2


def arrays(n):
    G = set(grid)
    for a, b in combinations(grid, 2):
        step = b - a
        u = tuple(range(a, a + n * step, step))
        if G.issuperset(u):
            yield "uniform", u
        # Equal subteams on common pitch, with a half-step phase shift.
        if step % 2:
            continue
        left = tuple(a + i * step for i in range(n // 2))
        if not G.issuperset(left):
            continue
        for c in grid:
            if (c - a) % step != step // 2:
                continue
            both = left + tuple(c + i * step for i in range(n - n // 2))
            if G.issuperset(both):
                yield "stagger", tuple(sorted(both))


def optimize(n):
    best = {}

    def try_layout(name, u):
        mask, m, two = score(u)
        mean = sum(m) / 2
        k = (
            (min(m), mean, two)
            if name in ("minimax", "uniform")
            else (mean, two, min(m))
        )
        if name not in best or k > best[name][0]:
            best[name] = (
                k,
                dict(
                    km=u,
                    mean_hit=mean,
                    two_hit=two,
                    mean_miss_by_mode=[1 - x for x in m],
                    worst_P0_bound=0.04 if mask == full else 1,
                ),
            )

    # Null-coverage locations never improve either unconstrained objective.
    for u in combinations([y for y in grid if masks[y]], n):
        try_layout("minimax", u)
        try_layout("detection_first", u)
    for name, u in arrays(n):
        if name == "uniform":
            try_layout("uniform", u)
            try_layout("uniform_mean", u)
        try_layout("Arrokoth_adaptation", u)
    return {k: r for k, (_, r) in best.items()}


def minimum(available):
    # First uncovered coordinate forces an interval. Farthest-reaching wins by exchange.
    layout = []
    for _, x in cells:
        if any(x <= y <= x + 1 for y in layout):
            continue
        options = [y for y in available if x <= y <= x + 1]
        if not options:
            return None
        layout.append(max(options))
    return layout


def uncovered(centers, r):
    gaps = []
    for a, b in modes:
        cursor = a - 1
        for c in sorted(centers):
            if c - r > cursor:
                gaps.append([cursor, min(b + 1, c - r)])
            cursor = max(cursor, c + r)
            if cursor >= b + 1:
                break
        if cursor < b + 1:
            gaps.append([cursor, b + 1])
    return gaps


def replay(path):
    # A report is an externally audited statement, not inferred from a D/R pair.
    with (base / "sites.csv").open() as stream:
        sites = {r["ID"]: r for r in csv.DictReader(stream)}
    seen = set()
    ys = []
    actual = []
    vetoes = []
    fields = (
        "ID,outcome,lat,lon,height_m,start_s_CA,end_s_CA,max_frame_s,"
        "max_clock_s,snr,continuous,injection_audited,blend_cleared,clock_audited"
    ).split(",")
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = csv.DictReader(f, strict=True)
        if rows.fieldnames != fields:
            raise ValueError("expected exactly the coverage.csv header in order")
        for r in rows:
            if (
                None in r
                or not r["outcome"]
                or (r["outcome"] == "null" and any(v is None for v in r.values()))
            ):
                raise ValueError("malformed coverage row")
            if r["outcome"] not in {
                "null",
                "missing",
                "lost",
                "cloud",
                "candidate",
                "ambiguous",
            }:
                raise ValueError("unknown outcome")
            name = r["ID"]
            if name not in sites or name in seen:
                raise ValueError("unknown or repeated ID")
            seen.add(name)
            if r["outcome"] in ("lost", "cloud", "missing"):
                continue
            if r["outcome"] != "null" or r["blend_cleared"] != "yes":
                vetoes.append(name)
                continue
            y = int(sites[name]["offset_km"])
            vals = [
                float(r[k])
                for k in (
                    "lat",
                    "lon",
                    "height_m",
                    "start_s_CA",
                    "end_s_CA",
                    "max_frame_s",
                    "max_clock_s",
                    "snr",
                )
            ]
            if not all(map(math.isfinite, vals)):
                raise ValueError("nonfinite")
            lat, lon, h, t0, t1, frame, clock, snr = vals
            if not (47 < lat < 53 and 7.95 <= lon <= 8.3 and -50 < h < 1500):
                continue
            t, z, _ = local(lat, lon, h)
            if (
                abs(z - y) <= 0.05
                and abs(t) < 35
                and t0 <= -136
                and t1 >= 104
                and 0 < frame <= 0.025
                and 0 <= clock <= 0.005
                and snr >= 10
                and all(
                    r[k] == "yes"
                    for k in (
                        "continuous",
                        "injection_audited",
                        "blend_cleared",
                        "clock_audited",
                    )
                )
            ):
                ys.append(y)
                actual.append(z)
    # Erode each interval by 50 m to require a separately validated local error allowance.
    gaps = uncovered(actual, 0.95)
    return dict(
        action="REFER FOR INDEPENDENT REDUCTION" if vetoes else "ABSTAIN",
        usable_offsets=sorted(ys),
        projected_km=actual,
        vetoes=vetoes,
        conditional_uncovered=gaps,
        conditional_bound=0.04 if not gaps and not vetoes else 1,
        field="ABSTAIN",
        reason="geometric veto survives all site reports",
    )


def run():
    generate(grid)
    plan = minimum(grid)
    out = dict(
        field="ABSTAIN",
        threshold=0.05,
        edge_on_bounds=veto(),
        density_check=hidden(19.7, 4.30, 72, 14.27),
        hypothetical=dict(
            grid=grid,
            layout=plan,
            lower_by_length=len(cells) / 2,
            budgets={str(n): optimize(n) for n in (6, len(plan))},
        ),
    )
    (base / "certificate.json").write_text(json.dumps(out, indent=2) + "\n")
    return out


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reports", nargs="?")
    parser.add_argument(
        "--private-detail",
        action="store_true",
        help="include local gap endpoints and site IDs",
    )
    args = parser.parse_args()
    if not args.reports:
        print(json.dumps(run(), indent=2))
    else:
        result = replay(args.reports)
        if not args.private_detail:
            result = {
                k: result[k] for k in ("action", "field", "conditional_bound", "reason")
            } | {
                "usable_count": len(result["usable_offsets"]),
                "veto_count": len(result["vetoes"]),
                "gap_count": len(result["conditional_uncovered"]),
            }
        print(json.dumps(result, indent=2))
