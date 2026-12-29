"""Independent signed-component and coverage replay. No project imports or data fetch."""

import json
from fractions import Fraction as Q
from functools import cache
from hashlib import sha256
from itertools import combinations, pairwise, product
from math import ceil, factorial, floor, lcm
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PINS = {
    "event.json": "fd7804339fecfd84d7583732124e0ce65617ef8a86bc834614fc96e5d7ac27a8",
    "dr4-protocol.json": "a384697eb15b3a41a39a2d642c4d8b98e1ddb30d9b94ba215a2c4bf53d00c4c4",
    "cadence/targets.json": "6a0e6501ddd0e86906a9cf4f4c826b6ffeb6d3a2c764458e98eb4fd4ac89944b",
    "certificate.json": "39fab2010d96f5bd91e4783a646adb48a2f89b24543774b28cac8da1d3025b81",
    "protocol.md": "f6961f76b275beedd5f5feb3a3df44201f6d5195733bbc60f7b04540f1d066fa",
    "cadence/east/two_images/array-plan.md": "e65fd059c96ce1db4e5bffbe30d35322b71a3118e6cf01a0bd2276a2f2a72eed",
    "cadence/east/two_images/report.json": "a4f40c5a32524eda5704f4b5b420f11a9eb6d38a00aa5c89af72bf0a2a589f4c",
}
MM = 10**6
PI = Q("3.141592653589793238462643383279")
EPS = Q(1, 10**12)
TINY = Q(1, 10**18)
GRID = tuple(range(-92, -82)) + tuple(range(-71, 50, 20)) + tuple(range(64, 75))


def check(test, reason):
    if not test:
        raise ValueError(reason)


def sealed():
    assets = {}
    for path, digest in PINS.items():
        b = (ROOT / path).read_bytes()
        check(sha256(b).hexdigest() == digest, "input " + path)
        if path.endswith(".json"):
            assets[path] = json.loads(b, parse_float=Q)
    return assets


def parameters(data):
    models = {}
    for r in data["event.json"]["windows"]:
        periods = [3600 * (r[1] + s * r[2]) for s in (-1, 1)]
        for n in (4, 8):
            models[f"GM{r[0]}.{n // 4}"] = [(r[n] + r[n + 1]) ** 2, *periods]
    grid = data["dr4-protocol.json"]
    for i, j, name in product((0, 1), (0, 1), ("area_equivalent", "primary")):
        p = grid["periods_h"][j]
        delta = Q(data["cadence/targets.json"]["dr4_period_error_h"][j])
        r2 = (grid["relative_radii"][i] * grid["primary_radius_km"]) ** 2
        if name == "area_equivalent":
            r2 /= 1 + grid["ratios"][i] ** 2
        models[f"DR4.{i + 1}.{name}.{j + 1}"] = [
            r2,
            3600 * (p - delta),
            3600 * (p + delta),
        ]
    check(len(models) == 16, "frozen labels")
    return models


@cache
def cs(t, p):
    # Exact rational Horner polynomials, final rounding only. Error < 1e-18.
    angle = 2 * PI * t / p
    if angle >= Q(3, 2):
        check(angle < 3, "unsupported argument")
        h, k = cs(Q(t, 2), p)
        # The half-angle values have error below 1e-19 each.
        return h * h - k * k, 2 * h * k
    check(
        0 < angle < Q(3, 2) and Q(3, 2) ** 27 / factorial(27) < TINY / 100, "trig range"
    )
    x = -(angle**2)
    c = s = Q(1)
    for n in range(26, 0, -2):
        c = 1 + x * c / ((n - 1) * n)
        s = 1 + x * s / (n * (n + 1))

    def round20(y):
        return Q(round(10**20 * y), 10**20)

    return round20(c), round20(angle * s)


def mm(x):
    # The comparison uses exact fractions and numbers <1100 km. The enclosures
    # below include angle, arithmetic and final rounding errors.
    a, b = MM * (x - EPS), MM * (x + EPS)
    check(floor(a) == floor(b) and ceil(a) == ceil(b), "ambiguous millimetre")
    return [floor(a), ceil(b)]


def check_support(pair, q, model, reported, shared=Q(1, 4), extra=Q(1, 2)):
    r2, pmin, pmax = model
    x, y = pair
    check(1800 <= q and (q - 900) * 4 < pmin and (q + 900) * 2 < pmin < pmax, "arc")
    check(
        x * y > 0 and min(abs(x), abs(y)) > shared + extra and max(abs(x), abs(y)) < 99,
        "signed domain",
    )
    # Project the sampled component and its quadrature forward from the
    # more recent image. Enumerate both signs of *one* bias and both errors.
    guesses = []
    for p in (pmin, pmax):
        c, s = cs(900, p)
        a, b = cs(q - 900, p)
        check(b > Q(9, 100) + TINY, "short arc")
        for bias, e, f in product((-shared, shared), (-extra, extra), (-extra, extra)):
            u = x + bias + e
            v = y + bias + f
            guesses.append(c * u - s * (v - a * u) / b)
    # Each trig value errs by <1e-18. For |u|,|v|<=100 and b>0.09,
    # first derivative bounds for the four values sum to <30000.
    l = mm(min(guesses))
    h = mm(max(guesses))
    check(reported["outer_mm"] == [l[0], h[1]], "outer support")
    if "inner_mm" not in reported:
        return
    check(reported["inner_mm"] == [l[1], h[0]], "inner support")
    # Check a physically realizable projected trajectory at every allowed
    # period and error, including points between the two extreme solutions.
    j = shared + extra
    c0 = cs(q - 900, pmin)[0] - TINY
    c1, b1 = cs(q - 900, pmax)
    bound = max(
        abs(Y - X * C)
        for X, Y, C in product((x - j, x + j), (y - j, y + j), (c0, c1 + TINY))
    )
    a2 = (abs(x) + j) ** 2 + (bound / (b1 - TINY)) ** 2
    limit = reported["amplitude_bound_mm"]
    check(a2 <= Q(limit, MM) ** 2 <= r2 and Q(limit - 1, MM) ** 2 < a2, "amplitude")


def ambiguity(model, rows):
    # Substitute a constant first and second component into the projected
    # oscillator. The event value falls faster at the shorter period.
    r2, fast, slow = model
    check(fast == 44100 and slow == 60588 and r2 == Q("1090.27") ** 2, "GM1.2")
    cover = 1800
    for row in rows:
        a, b = row["earlier_lead_s"]
        m = row["equal_readings_km"]
        check(
            a == cover and b > a and b + 900 < fast / 2 and 0 < m < 1100,
            "lead partition",
        )
        values = []
        for p in (fast, slow):
            c, s = cs(900, p)
            h, k = cs(Q(a - 900, 2), p)
            check(h > Q(3, 4) and s > 0, "monotonic witness")
            values.append(m * (c - s * k / h))
        gap = mm(values[1] - values[0])
        den = cs(Q(b - 900, 2), fast)[0]
        check(
            den > Q(3, 4) and gap[0] > 8 * MM and gap == row["minimum_gap_mm"],
            "indistinguishable pair",
        )
        amp = mm(m / den)
        check(
            amp == row["max_amplitude_mm"] and Q(amp[1], MM) ** 2 <= r2,
            "orbital amplitude",
        )
        cover = b
    check(cover == 10800, "unproved leads")


def verify_signed(data, d):
    models = parameters(data)
    check(
        set(d)
        == {
            "ambiguity_GM1.2",
            "array_plan",
            "equal",
            "evidence",
            "field",
            "measured_images",
            "near_lead_s",
            "restricted",
            "separate_error_mm",
            "shared_error_mm",
        }
        and d["evidence"] == "synthetic examples"
        and d["array_plan"] == "222b76566a3a80d7440c99abbcba47189ebfd87b"
        and d["field"] == "ABSTAIN"
        and type(d["measured_images"]) is int
        and d["measured_images"] == 0
        and d["near_lead_s"] == 900
        and (d["shared_error_mm"], d["separate_error_mm"]) == (250000, 500000),
        "study",
    )
    ambiguity(models["GM1.2"], d["ambiguity_GM1.2"])
    e = d["equal"]
    check(
        e["by_label"].keys() == models.keys()
        and e["readings_mm"] == [70 * MM] * 2
        and e["earlier_lead_s"] == 1800
        and e["opposite_sign_possible"] is True,
        "equal components",
    )
    for name, model in models.items():
        sample = e["by_label"][name]
        reflected = [-x for x in reversed(sample["exact_readings_mm"])]
        check_support((-70, -70), 1800, model, {"outer_mm": reflected}, 0, 0)
        check(reflected[1] < 0, "unsigned data do not fix a positive component")
        check_support((70, 70), 1800, model, sample)
        check_support(
            (70, 70), 1800, model, {"outer_mm": sample["exact_readings_mm"]}, 0, 0
        )
    # Monotone in the separate error. Bracket the largest safe value by
    # checking both inequalities again at consecutive integer millimetres.
    i, j = e["max_separate_mm"]
    check(0 < i == j - 1 and j < 500000, "tolerance width")
    bad = []
    for r in (i, j):
        for key, (_, fast, slow) in models.items():
            for side, p in enumerate((fast, slow)):
                z = 1 if side else -1
                u = Q(70) + z * (Q(1, 4) + Q(r, MM))
                v = Q(70) + z * (Q(1, 4) - Q(r, MM))
                value = 2 * cs(900, p)[0] * u - v
                margin = (73 - value) if side else (value - 65)
                check(abs(margin) > EPS, "tolerance endpoint")
                if margin < 0:
                    check(r == j, "unsafe claimed endpoint")
                    bad.append([key, side])
    check(bad and sorted(bad) == sorted(e["limiting_ends"]), "limiting solution")
    report = data["cadence/east/two_images/report.json"]["panels"]["restricted"]["3"][
        "affine"
    ]
    check(
        d["restricted"]["earlier_lead_s"] == 8460 == report["earlier_lead_s"],
        "example lead",
    )
    den = report["lambda_e15"]
    diff = report["d_e15"]
    for row, y in zip(d["restricted"]["alternatives"], (-88, 69), strict=True):
        check(row["time_zero_mm"] == y * MM, "trajectory")
        pair = row["readings_mm"]
        for t, observed in zip((900, 8460), pair, strict=True):
            x = cs(t, 51372)[0] * y * MM
            check(
                round(x) == observed and abs(x - observed) < Q(1, 2) - MM * EPS,
                "sample rounding",
            )
        check_support([Q(v, MM) for v in pair], 8460, (100**2, 50400, 54000), row)
        estimate = Q(10**15 * (pair[0] - pair[1]) + diff * (pair[0] + pair[1]), 2 * den)
        allowance = MM * (3 - Q((report["headroom_ticks"][0] - 50000000) * 10**7, den))
        check(
            row["affine_mm"]
            == [floor(estimate - allowance), ceil(estimate + allowance)],
            "affine interval",
        )


class Scores:
    def __init__(self, bands):
        self.bands = bands
        self.parts = []
        self.required = set()
        denom = [4 * MM * (b - a) for a, b in bands]
        self.unit = lcm(*denom)
        # Integrate the piecewise-linear convolution on the actual cutpoints.
        for index, (a, b) in enumerate(bands):
            knots = {a - MM, b - MM, a + MM, b + MM}
            knots.update(y * MM for y in GRID if a - MM < y * MM < b + MM)
            ordered = sorted(knots)
            for x, y in pairwise(ordered):
                middle = x + y
                choices = frozenset(
                    t for t in GRID if abs(middle - 2 * t * MM) < 2 * MM
                )
                check(len(choices) == 2 and y - x <= MM, "cell support")
                self.required.update(choices)
                area = sum(max(0, min(b, z + MM) - max(a, z - MM)) for z in (x, y))
                self.parts.append(
                    (index, choices, area * (y - x) * (self.unit // denom[index]))
                )
        self.active = sorted(self.required)
        self.total = self.stats(self.active)
        check(self.total == (self.unit, self.unit, 2 * self.unit), "double coverage")

    def stats(self, layout):
        numbers = [0, 0, 0]
        for k, options, weight in self.parts:
            hits = sum(y in layout for y in options)
            if hits:
                numbers[k] += weight
                if hits == 2:
                    numbers[2] += weight
        return tuple(numbers)

    def gaps(self, layout):
        out = []
        for k, (a, b) in enumerate(self.bands):
            for x in range((a - MM) // MM, ceil(Q(b + MM, MM))):
                if not {x, x + 1}.intersection(layout):
                    out.append([k, max(MM * x, a - MM), min(MM * (x + 1), b + MM)])
        return out

    def confirm(self, record, n):
        layout = record["positions_km"]
        check(
            sorted(set(layout)) == layout
            and len(layout) == n
            and set(layout) <= set(GRID)
            and all(type(x) is int for x in layout),
            "invalid deployment",
        )
        a, b, both = self.stats(layout)
        check(
            [str(Q(x, self.unit)) for x in (a, b)] == record["mode_hit"]
            and str(Q(a + b, 2 * self.unit)) == record["mean_hit"]
            and str(Q(both, 2 * self.unit)) == record["mean_two"]
            and record["simulated_upper_percent"] == (100 if self.gaps(layout) else 4),
            "score mismatch",
        )
        return a, b, both


def arithmetic(count):
    for first, last in combinations(GRID, 2):
        step, rest = divmod(last - first, count - 1)
        if not rest:
            row = tuple(range(first, last + 1, step))
            if set(row) <= set(GRID):
                yield step, row


def benchmarks(scores, n, report):
    regular = {v for _, v in arithmetic(n)}
    stagger = set(regular)
    for p, left in arithmetic(n // 2):
        for pitch, right in arithmetic(n - n // 2):
            if pitch == p and 2 * ((right[0] - left[0]) % p) == p:
                stagger.add(tuple(sorted(left + right)))
    # Account for layouts with any number of useless offsets.
    unrestricted = [
        scores.stats(combo)
        for count in range(n + 1)
        for combo in combinations(scores.active, count)
    ]
    regimes = {
        "minimax": None,
        "detection_first": None,
        "uniform": regular,
        "uniform_mean": regular,
        "Arrokoth_adaptation": stagger,
    }
    check(set(regimes) == set(report), "missing competitor")
    for method, available in regimes.items():
        choice = report[method]
        given = scores.confirm(choice, n)
        if available is not None:
            check(tuple(choice["positions_km"]) in available, "array shape")
        candidates = unrestricted if available is None else map(scores.stats, available)

        def key(stats, robust=method in ("uniform", "minimax")):
            x, y, z = stats
            return (min(x, y), x + y, z) if robust else (x + y, z, min(x, y))

        check(key(given) == max(map(key, candidates)), "objective " + method)


def verify_layout(data, signed, report, hash_value):
    check(
        set(report)
        == {
            "budgets",
            "confirmed_sites",
            "continuous_lower",
            "credited_core_mm",
            "decision_limit_percent",
            "design_outer_mm",
            "evidence",
            "field",
            "integer_upper",
            "losses",
            "minimum_every_single_loss_km",
            "old_domain",
            "primary_translation_mm",
            "source_sha256",
            "true_component_inner_mm",
            "unresolved_gap",
        }
        and report["source_sha256"] == hash_value
        and type(report["confirmed_sites"]) is int
        and report["field"] == "ABSTAIN"
        and report["confirmed_sites"] == 0
        and report["evidence"] == "conditional, simulated integer offsets"
        and report["decision_limit_percent"] == 5
        and report["primary_translation_mm"] == [-MM, MM]
        and report["credited_core_mm"] == MM,
        "domain or field claim",
    )
    alt = signed["restricted"]["alternatives"]
    inner = [row["inner_mm"] for row in alt]
    outer = [row["outer_mm"] for row in alt]
    check(
        inner == report["true_component_inner_mm"]
        and outer == report["design_outer_mm"],
        "support",
    )
    # Three points more than 2 km apart in each inner translated interval
    # require six different cameras, even if sites can be arbitrary real numbers.
    points = []
    for a, b in inner:
        points.extend((a - MM, Q(a + b, 2), b + MM))
    check(
        all(v - u > 2 * MM for u, v in pairwise(points))
        and len(points) == 6 == report["continuous_lower"] == report["integer_upper"]
        and report["unresolved_gap"] == 0,
        "continuous lower bound",
    )
    old = data["certificate.json"]["hypothetical"]
    check(tuple(old["grid"]) == GRID and len(old["layout"]) == 9, "original grid")
    prior = Scores([[-91 * MM, -85 * MM], [65 * MM, 73 * MM]])
    prior.confirm(report["old_domain"], 9)
    check(
        report["old_domain"]["positions_km"] == old["layout"]
        and not prior.gaps(old["layout"]),
        "old domain",
    )
    scores = Scores(outer)
    check(scores.active == report["minimum_every_single_loss_km"], "backup grid")
    check(set(report["budgets"]) == {"5", "6"}, "missing budget")
    for n in (5, 6):
        benchmarks(scores, n, report["budgets"][str(n)])
    selected = report["budgets"]["6"]["minimax"]["positions_km"]
    check(not scores.gaps(selected), "incomplete upper bound")
    for p, loss in zip(selected, report["losses"], strict=True):
        others = [x for x in selected if x != p]
        check(
            loss["lost_km"] == p
            and scores.gaps(others) == loss["gap_cells_mm"]
            and loss["after"]["positions_km"] == others,
            "missing offset",
        )
        scores.confirm(loss["after"], 5)
        fixes = [x for x in GRID if x not in selected and not scores.gaps(others + [x])]
        check(fixes == loss["distinct_replacements_km"], "substitute positions")


def intersects(planes):
    # The intersection is compact and convex. Any nonempty intersection has
    # a vertex. Enumerate nonparallel boundary pairs in homogeneous coordinates.
    rows = list(planes) + [(1, 0, 0), (-1, 0, 2), (0, 1, 0), (0, -1, 1)]
    for (a, b, c), (u, v, w) in combinations(rows, 2):
        scale = a * v - b * u
        if scale:
            x = b * w - c * v
            y = c * u - a * w
            if all((g * x + h * y + j * scale) * scale >= 0 for g, h, j in rows):
                return True
    return False


def physical_plane(model, q, width, target, cut):
    r2, short, long = model
    i, hx, hy = cut
    freq_period = long if i % 2 else short
    h, k = Q(hx, 10**12), Q(hy, 10**12)
    check(h * h + k * k <= r2 <= 1100**2, "support vector")
    cp, sp = cs(900, freq_period)
    cq, sq = cs(q, freq_period)

    def score(lam, d):
        # Evaluate exactly the signed dot product defined in proof.md.
        x = lam - ((1 + d) * cp - (1 - d) * cq) / 2
        y = -((1 + d) * sp - (1 - d) * sq) / 2
        return width * lam - Q(d, 4) - h * x - k * y

    t = score(0, 0)
    # Each component error is below 1e-18 because the nonnegative
    # trigonometric weights sum to one. 2*1100*1e-18 < 1e-13 km.
    line = score(1, 0) - t, score(0, 1) - t, t - target + Q(1, 10**13)
    scale = lcm(*(x.denominator for x in line))
    return tuple(int(x * scale) for x in line)


def verify_planes(data, doc):
    wide = parameters(data)
    names = sorted(wide)
    checks = 0
    for tag, width in product(("restricted", "expanded"), (3, 4)):
        models = (
            [wide[key] for key in names]
            if tag == "expanded"
            else [(126**2, 14 * 3600, 15 * 3600)]
        )
        group = doc["profiles"][tag + str(width)]
        for q, record in zip(range(1800, 10801, 60), group, strict=True):
            lead, low, _, _, cuts = record
            check(
                lead == q
                and 0 < len(cuts) <= 3
                and all(
                    type(v[0]) is int and 0 <= v[0] < 2 * len(models) for v in cuts
                ),
                "cut endpoints",
            )
            target = Q(low + 2, 10**8)
            inequalities = [
                physical_plane(models[cut[0] // 2], lead, width, target, cut)
                for cut in cuts
            ]
            check(
                not intersects(inequalities),
                "signed support intersects at " + str(lead),
            )
            checks += 1
    check(checks == 604, "missing upper tests")


def canonical(raw):
    doc = json.loads(raw)
    check(
        (json.dumps(doc, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
        == raw,
        "noncanonical report",
    )
    return doc


def run():
    data = sealed()
    verify_planes(data, json.loads((HERE / "planes.json").read_bytes()))
    raw = (HERE / "signed.json").read_bytes()
    signed = canonical(raw)
    verify_signed(data, signed)
    report = canonical((HERE / "array.json").read_bytes())
    verify_layout(data, signed, report, sha256(raw).hexdigest())
    print(
        "604 signed plane checks, two continuous ambiguity intervals, 16 labels, 10 matched optima, six losses. ABSTAIN."
    )


if __name__ == "__main__":
    run()
