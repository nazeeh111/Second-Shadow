"""Cross-check the post-freeze comparison with ordered statistics and enumeration."""

import csv
import json
import math
from hashlib import sha256
from itertools import combinations
from pathlib import Path

from geometry import local
from optimality import objective, regular, weights

ROOT = Path(__file__).resolve().parents[1]
REGIONS = ((-92, -84), (64, 74))
X = [x for a, b in REGIONS for x in range(a, b + 1)]
CELLS = [x for a, b in REGIONS for x in range(a, b)]
OFFSETS = [
    -4.0,
    -2.0,
    11.3,
    11.6,
    22.3,
    25.1,
    34.1,
    35.4,
    44.0,
    54.3,
    63.3,
    78.1,
    -80.5,
    -76.3,
    -66.6,
    -65.5,
    -55.0,
    -50.4,
    -43.9,
    -37.2,
    -23.1,
    -21.3,
    -12.1,
    -4.1,
]


def expect(x, msg):
    if not x:
        raise ValueError(msg)


def normal(radius, count):
    # At least k hits iff one consecutive block of k sorted positions hits.
    # Intersect within each such block, then take the union.
    a = sorted(OFFSETS)
    ends = []
    for i in range(len(a) - count + 1):
        start, stop = a[i + count - 1] - radius, a[i] + radius
        if start > stop:
            continue
        if ends and start <= ends[-1][1]:
            ends[-1][1] = max(ends[-1][1], stop)
        else:
            ends.append([start, stop])
    s = 44.614 * math.sqrt(2)
    return 1 - math.fsum((math.erf(b / s) - math.erf(a / s)) / 2 for a, b in ends)


def method(meta):
    expect(
        meta["stations"] == 24
        and meta["sigma_m"] == 44614
        and meta["probability_denominator"] == 10**12,
        "historical inputs",
    )
    cases = meta["cases"]
    expect(
        len(cases) == 4
        and {(v["diameter_km"], v["required_chords"]) for v in cases}
        == {(d, k) for d in (20, 40) for k in (1, 2)},
        "missing history",
    )
    for r in cases:
        d, k = r["diameter_km"], r["required_chords"]
        reach = math.sqrt((d / 2) ** 2 - (d / 4) ** 2)
        for key, err in (("nominal", 0), ("each_offset_within_50m", 0.05)):
            lo, hi = r[key]
            lower = normal(reach + err, k) * 10**12
            upper = normal(reach - err, k) * 10**12
            expect(
                0 <= lower - lo <= 100 and 0 <= hi - upper <= 100,
                "incorrect Gaussian bound",
            )


def enumeration(n):
    # An unused useful site always improves one criterion without degrading
    # the other. In the adjacent open support cell there is at most one
    # other possible center. Ignore the eight zero-mass sites only here.
    masks = [sum(1 << j for j, x in enumerate(CELLS) if y in (x, x + 1)) for y in X]
    measure = [sum(weights(x)) for x in CELLS]
    halves = [
        [
            sum(v for i, v in enumerate(measure[u : u + 9]) if m >> i & 1)
            for m in range(512)
        ]
        for u in [0, 9]
    ]

    def total(bits):
        return halves[0][bits & 511] + halves[1][bits >> 9]

    outcomes = {}
    for subset in combinations(range(len(X)), n):
        once = twice = 0
        for j in subset:
            twice |= once & masks[j]
            once |= masks[j]
        key = (total(once), total(twice))
        if key not in outcomes:
            outcomes[key] = tuple(X[i] for i in subset)
    # Keep largest second score per first score, then check all first scores.
    high = {}
    for a, b in outcomes:
        high[a] = max(high.get(a, -1), b)
    return {
        k: u
        for k, u in outcomes.items()
        if high[k[0]] == k[1]
        and not any(a > k[0] and b >= k[1] for a, b in high.items())
    }


def row_values(row, grid, n):
    u = tuple(row["offsets_km"])
    expect(len(u) == len(set(u)) == n and set(u) <= set(grid), "different resources")
    _, a, b = objective(u)
    expect((a, b) == (row["at_least_one"], row["at_least_two"]), "objective mismatch")
    expect(
        row["conditional_upper_percent"]
        == [4 if a == 192 else 100, 5 if b == 192 else 100],
        "misstated bound",
    )
    return (a, b), u


def campaigns(data):
    h = json.loads((ROOT / "certificate.json").read_bytes())["hypothetical"]
    grid = h["grid"]
    expect(set(X) <= set(grid) and len(set(grid)) == 28, "wrong grid")
    for n in (6, 9):
        row = data[str(n)]
        expected = enumeration(n)
        submitted = dict(row_values(v, grid, n) for v in row["frontier"])
        expect(
            len(submitted) == len(row["frontier"]) and expected == submitted,
            "incomplete frontier",
        )
        series = [u for u, _ in regular(grid, n)]
        stagger = {
            tuple(sorted(l + r))
            for l, p in regular(grid, n // 2)
            for r, q in regular(grid, n - n // 2)
            if p == q and 2 * ((l[0] - r[0]) % p) == p
        }
        expect(
            row["regular_count"] == len(series)
            and row["half_stagger_count"] == len(stagger),
            "array count",
        )
        for label, teams in (
            ("regular", series),
            ("half_stagger", stagger),
            ("unrestricted", expected.values()),
        ):
            for m, key in enumerate(("one_first", "two_first")):

                def ordering(team, m=m):
                    v = objective(team)
                    return -v[1 + m], -v[2 - m], team

                winner = min(teams, key=ordering)
                expect(
                    row_values(row["new"][label][key], grid, n)[1] == winner,
                    "wrong best layout",
                )
        original = h["budgets"][str(n)]
        expect(row["original"].keys() == original.keys(), "missing design")
        for label, v in row["original"].items():
            expect(
                row_values(v, grid, n)[1] == tuple(original[label]["km"]),
                "revised original",
            )


def cost(rows):
    with (ROOT / "sites.csv").open() as f:
        inputs = list(csv.DictReader(f))
    coords = {
        r["ID"]: [
            int(r["offset_km"]),
            local(float(r["lat_N"]), float(r["lon_E"]), 0)[1],
        ]
        for r in inputs
        if r["status"] == "SIMULATED"
    }
    expect(len(coords) == 56 and len(rows) == 8, "wrong population")
    seen = set()
    for r in rows:
        m, radius, loss = key = r["capacity"], r["radius_m"], r["losses"]
        expect(
            m in (1, 2)
            and radius in (950, 1000)
            and loss in (0, 1)
            and key not in seen,
            "wrong scenario",
        )
        seen.add(key)
        k = 2 + loss
        possible = {
            s: x[int(radius == 950)] for s, x in coords.items() if m == 2 or s[0] == "A"
        }
        # At 0.95 km every integer knot forces k occupants of that offset.
        # At 1 km every open unit cell forces k on its two ends together.
        if radius == 950:
            bound = k * len(X) if k <= m else None
            maximum = m
            expect(
                all(sum(abs(z - y) <= 0.95 for z in possible.values()) == m for y in X),
                "unexpected knot",
            )
        else:
            # On each odd chain take disjoint pairs and the final endpoint.
            # Endpoint demand is at least max(0,k-m). This is also attainable.
            maximum = 2 * m
            bound = (
                sum((b - a) // 2 * k + max(0, k - m) for a, b in REGIONS)
                if k <= 2 * m
                else None
            )
        if bound is None:
            expect(
                r["feasible"] is False and r["maximum_at_obstruction"] == maximum,
                "missed infeasibility",
            )
            continue
        used = r["instruments"]
        expect(
            r["feasible"] is True
            and len(set(used)) == len(used) == r["count"] == bound
            and set(used) <= possible.keys()
            and r["deletions_verified"] == bound * loss
            and r["conditional_upper_percent"] == 5,
            "bad multicover",
        )
        # Equal radii. The union over all blocks of k consecutive sites must
        # cover each full band. This implies survival of any declared losses.
        centers = sorted(possible[name] for name in used)
        for a, b in REGIONS:
            end = a
            for i in range(len(centers) - k + 1):
                if centers[i + k - 1] - radius / 1000 <= end:
                    end = max(end, centers[i] + radius / 1000)
            expect(end >= b, "gap in claimed coverage")


def verify(data):
    expect(
        data["field"] == "ABSTAIN"
        and data["domain"] == "simulated sites only"
        and data["loss_condition"]
        == "fixed deletion with conditional survivor guarantees"
        and data["mass_denominator"] == 192,
        "unsafe scope",
    )
    method(data["arrokoth"])
    campaigns(data["matched"])
    cost(data["two_required"])


if __name__ == "__main__":
    for file, expected in (
        (
            "event.json",
            "fd7804339fecfd84d7583732124e0ce65617ef8a86bc834614fc96e5d7ac27a8",
        ),
        (
            "certificate.json",
            "39fab2010d96f5bd91e4783a646adb48a2f89b24543774b28cac8da1d3025b81",
        ),
        (
            "sites.csv",
            "3260bac62b907c78b4bbbb2127da01a47373bb81704e7e265984d6fea4a1f943",
        ),
    ):
        expect(
            sha256((ROOT / file).read_bytes()).hexdigest() == expected,
            "frozen input changed",
        )
    verify(json.loads((ROOT / "comparison/results.json").read_bytes()))
    print(
        "PASS Gaussian replay, both frontiers and all eight two-chord cost checks. Field ABSTAIN."
    )
