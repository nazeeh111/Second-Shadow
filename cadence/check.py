"""Verify all schedule claims with period-domain inequalities and spherical dot products.

No import from the planner. The only numerical primitives used from the
two-event checker are Machin pi bounds, sin/cos enclosures and its sky dot test.
"""

import json
from fractions import Fraction as Q
from functools import lru_cache
from hashlib import sha256
from itertools import combinations
from math import isqrt
from pathlib import Path

from epochs.check import LOCK as PREVIOUS
from epochs.check import PI, forward, scaled, sky

HERE = Path(__file__).resolve().parent
LOCK = {
    **PREVIOUS,
    "protocol.md": "f6961f76b275beedd5f5feb3a3df44201f6d5195733bbc60f7b04540f1d066fa",
    "forecast.json": "80bdd37c1412cdd5c9ddeadc9e76a72439a3ade0d31321a21e384817781850f7",
    "cadence/targets.json": "6a0e6501ddd0e86906a9cf4f4c826b6ffeb6d3a2c764458e98eb4fd4ac89944b",
    "cadence/plan.md": "fbc53b1c4e0bd3fe31c8e235aa93894564161577df3764f3b0121938a9eb7aa9",
}
S = 10**12
PAIRS = ("01", "02", "03", "12", "13", "23")
SETS = ("0", "01", "02", "03", "012", "013", "023", "0123")
ZERO = Q(0)
TIMES = (ZERO, Q(1966328, 10), Q(8327368, 10), Q(8495538, 10))


def need(condition, what):
    if not condition:
        raise ValueError(what)


def keys(obj, expected):
    need(type(obj) is dict and obj.keys() == set(expected), "missing or surplus case")


def quotient(x):
    return abs(x - round(x))


def rays():
    for key, pin in LOCK.items():
        need(
            sha256((HERE.parent / key).read_bytes()).hexdigest() == pin,
            "changed file " + key,
        )
    return [
        "06 39 06.4170 +21 31 03.839",
        "06 36 57.4055 +21 31 33.491",
        "06 29 50.6175 +21 33 00.019",
        "06 29 39.2781 +21 33 02.461",
    ]


def family():
    # Separately transcribed radius endpoints, not the solver's uncertainty code.
    for row in range(1, 5):
        p, e, a, b, r, s = (
            (1454, 229, 5682, 5165, 240, 1900)
            if row % 2
            else (1427, 16, 7023, 6435, 215, 1905)
        )
        for j, (axis, radius) in enumerate(((a, r), (b, s)), 1):
            yield (
                f"GM{row}.{j}",
                (
                    Q(36 * p),
                    Q(36 * e),
                    Q(1970 - radius, axis),
                    Q(1970 + radius, axis),
                    Q(axis, 100),
                ),
            )
    for i, (radius, axis) in enumerate(((1481, 43200), (9173, 52300)), 1):
        squared = (Q(19715 * axis, 10**7)) ** 2
        for mode in ("primary", "area_equivalent"):
            value = (
                squared if mode == "primary" else squared / (1 + Q(radius, 10000) ** 2)
            )
            amin = Q(isqrt((value * S * S).numerator // (value * S * S).denominator), S)
            for j, (ms, err) in enumerate(((7088, 30), (14293, 392)), 1):
                yield (
                    f"DR4.{i}.{mode}.{j}",
                    (
                        Q(18 * ms, 5),
                        Q(18 * err, 5),
                        Q(10000 - radius, axis),
                        Q(10000 + radius, axis),
                        amin,
                    ),
                )


def directed_sine(x):
    """Allow signed angles strictly within a quarter cycle."""
    lo, hi = forward(abs(x), True)
    return (lo, hi) if x >= 0 else (-hi, -lo)


def projection(x, q, gap, p, h):
    need(type(x) is int and 0 <= x <= S, "invalid fraction")
    v = quotient(2 * gap / p)
    r = max(ZERO, (v - q) / 2 - 2 * h / p)
    lo, hi = forward(r, True)
    need(Q(x, S) <= lo and hi < Q(x + 2, S), "invalid separation floor")


@lru_cache(None)
def period_ranges(p, e, a, code, q_values, h):
    # Work directly in seconds per revolution. Apply the constraints to
    # a union of intervals, in the reverse order from the search code.
    q = dict(zip(PAIRS, q_values, strict=True))
    cells = [(p - e, p + e)]
    for left, right in reversed(list(combinations(code, 2))):
        dt = TIMES[int(right)] - TIMES[int(left)]
        angle = 2 * a + q[left + right]
        need(dt > 2 * h and (2 * dt - 4 * h) / (p + e) > angle, "zero winding possible")
        cuts = []
        for lo, hi in cells:
            low = int((2 * dt - 4 * h) / hi - angle)
            high = int((2 * dt + 4 * h) / lo + angle)
            for k in range(max(low, 1), high + 1):
                u = max(lo, (2 * dt - 4 * h) / (k + angle))
                v = min(hi, (2 * dt + 4 * h) / (k - angle))
                if u <= v:
                    cuts.append((u, v))
        cells = cuts
        if not cells:
            break
    return sorted([[x * S // 3600, -((-y * S) // 3600)] for x, y in cells])


def inner_case(row, p, e, k, code, dirs):
    keys(row, ("period_hours", "start", "end", "width"))
    P = Q(row["period_hours"]) * 3600
    start, end = Q(row["start"], S), Q(row["end"], S)
    need(
        p - e <= P <= p + e
        and (end - start) * S == row["width"]
        and Q(1, 20) < end - start < 1,
        "phase width or period",
    )
    for idx in code:
        t = TIMES[int(idx)]
        left = start + 2 * (t - 780) / P
        right = end + 2 * (t + 780) / P
        center = round((left + right) / 2)
        bound = max(abs(left - center), abs(right - center)) + (
            dirs["0" + idx] if idx != "0" else ZERO
        )
        need(forward(bound, True)[1] <= k, "phase witness escapes")


def direction(example, idx, shift, stars):
    """Upper bound on projected distance / axis for a westward tangent orbit."""

    def read(x):
        h, m, s, d, j, t = map(Q, x.split())
        return (h + (m + s / 60) / 60) / 12, (d + (j + t / 60) / 60) / 180

    a, b = read(stars[0])
    ra, de = read(stars[idx])
    t = Q(example["phase_deg"]) / 180 + 2 * (TIMES[idx] + shift) / (
        3600 * Q(example["hours"])
    )
    t -= round(t)
    # Fold by half turns. The angle to the line uses the absolute dot product.
    dist = a - ra
    dot = (
        forward(b, True)[0] * forward(de, True)[0]
        + forward(b, False)[0] * forward(de, False)[0] * forward(dist, False)[0]
    )
    tangent = [forward(de, False)[i] * forward(dist, True)[i] for i in (0, 1)]
    low = forward(abs(t), False)[0] * dot + min(
        u * v for u in directed_sine(t) for v in tangent
    )
    need(0 < low <= 1, "ambiguous projection")
    return 1 - low * low


def shifted(sample, code, half, stars):
    keys(sample, ("hours", "phase_deg", "seconds"))
    need(Q("12.25") <= Q(sample["hours"]) <= Q("16.83"), "inadmissible period")
    for index, shift in zip(code, sample["seconds"], strict=True):
        need(type(shift) is int and abs(shift) <= half, "sample outside interval")
        need(
            direction(sample, int(index), shift, stars) < Q(1730, 5682) ** 2,
            "not nested",
        )


def central_limit(dirs, band):
    """Proof for all phases, poles and periods at padded half-width 745 seconds.

    The only surviving windings are fixed. Bound the longitude interpolation
    error for the three Gaia rays via a twice differentiable great-circle arc.
    The argument and quantifiers are in proof.md.
    """
    need(len(band) == 1, "unexamined period")
    pmin, pmax = (Q(x, S) for x in band[0])
    need(Q("12.49952") <= pmin <= pmax < Q("12.508"), "window of residual ambiguity")
    t1, t2 = TIMES[1:3]
    f = t1 / t2
    need(Q("0.236") < f < Q("0.2362"), "interpolation weight")
    # Maximum angle of the ray to an instantaneous hidden radius.
    alpha = Q("17.72630")
    k = Q(1730, 5682)
    need(forward(alpha / 180, True)[0] > k, "angular cap underestimated")
    theta = alpha + Q(745, 10) / pmin
    need(theta < 24 and 2 * theta + 3 < 90, "phase lift")
    for t, m in ((t1, 9), (t2, 37)):
        need(
            all(abs(2 * t / (3600 * p) - m) < Q(1, 2) for p in (pmin, pmax)),
            "different winding",
        )
    # slerp(n0,n2,f) dot n1, compare directly with cos(0.0089 degrees).
    lo, hi = dirs["02"]
    need(hi * 180 < Q("2.155"), "arc length")
    dot = (
        forward((1 - f) * lo, True)[0] * forward(dirs["01"][1], False)[0]
        + forward(f * lo, True)[0] * forward(dirs["12"][1], False)[0]
    ) / forward(hi, True)[1]
    mismatch = Q("0.0089")
    need(dot > forward(mismatch / 180, False)[1], "star interpolation")
    # Each endpoint ray's component normal to the plane has magnitude <= k.
    # The short connecting arc stays below M by the spherical interpolation formula.
    M = Q("0.305")
    need(k / forward(hi / 2, False)[0] + mismatch * PI[1] / 180 < M, "projection chart")
    lipschitz = Q("1.051")
    curvature = Q("0.337")
    need(
        (1 - M * M) * lipschitz**2 > 1 and M / (1 - M * M) < curvature,
        "derivative bounds",
    )
    need((hi * 180 + mismatch) * lipschitz < 3, "longitude excursion")
    # Degrees for the first derivative, radians within the second derivative.
    eps = (
        mismatch * lipschitz
        + Q("0.2362") * Q("0.764") / 2 * curvature * Q("2.155") ** 2 * PI[1] / 180
    )
    discrepancy = abs(9 - 37 * f) * 180
    need(
        eps < Q("0.01182") and discrepancy - 2 * theta > Q("0.01186"),
        "unresolved common-frequency obstruction",
    )


def verify(doc):
    stars = rays()
    keys(
        doc,
        (
            "inputs",
            "pair_angle_degrees",
            "time_tenths_s",
            "scale",
            "labels",
            "models",
            "extended",
            "counterexamples",
            "frozen_field_verdict",
            "new_exclusion",
            "forecast_changed",
        ),
    )
    need(
        doc["frozen_field_verdict"] == "ABSTAIN"
        and doc["new_exclusion"] is doc["forecast_changed"] is False
        and doc["scale"] == S
        and doc["inputs"] == LOCK,
        "evidence or decision drift",
    )
    need(
        doc["labels"] == ["gm21", "gm23", "gm30", "india"]
        and doc["time_tenths_s"] == [10 * x for x in TIMES],
        "epochs",
    )
    keys(doc["pair_angle_degrees"], PAIRS)
    dirs = {
        k: sky(stars[int(k[0])], stars[int(k[1])], doc["pair_angle_degrees"][k])
        for k in PAIRS
    }
    q = {k: v[1] for k, v in dirs.items()}
    table = doc["models"]
    models = dict(family())
    keys(table, models)
    for key, (p, e, k, z, a) in models.items():
        r = table[key]
        keys(
            r,
            (
                "containment_radius",
                "pair_projections",
                "schedules",
                "possible_four_at_745s_h",
            ),
        )
        small, large = scaled(r["containment_radius"])
        need(forward(small, True)[1] <= k <= forward(large, True)[0], "arcsine bounds")
        bounds = r["pair_projections"]
        keys(bounds, PAIRS)
        for pair, (h, g) in bounds.items():
            dt = TIMES[int(pair[1])] - TIMES[int(pair[0])]
            projection(h, q[pair], dt, p, 600)
            projection(g, q[pair], dt, p, 780)
        keys(r["schedules"], SETS)
        for code, trial in r["schedules"].items():
            keys(
                trial,
                (
                    "disjoint",
                    "protrusion",
                    "positive_excess_mm",
                    "possible_periods_h",
                    "hidden_interval",
                ),
            )
            y = max([0] + [bounds[j][1] for j in PAIRS if all(i in code for i in j)])
            x = Q(y, S)
            need(
                trial["protrusion"] is (x > k)
                and trial["disjoint"] is (x > z)
                and trial["positive_excess_mm"] == max(0, (x - k) * a * 10**6 // 1),
                "optimistic projection claim",
            )
            need(
                period_ranges(p, e, large, code, tuple(q.values()), 780)
                == trial["possible_periods_h"],
                "period coverage",
            )
            if trial["hidden_interval"] is not None:
                inner_case(trial["hidden_interval"], p, e, k, code, q)
        need(
            r["schedules"]["01"]["protrusion"]
            and r["schedules"]["01"]["positive_excess_mm"] >= 12475000,
            "nominal margin",
        )
        uncertain = period_ranges(p, e, large, "0123", tuple(q.values()), 745)
        need(uncertain == r["possible_four_at_745s_h"], "changed period remainder")
        if key in ("GM1.1", "GM3.1"):
            central_limit(dirs, uncertain)
        else:
            need(uncertain == [], "missing stress model")
    keys(doc["counterexamples"], ("0", "02", "03", "0123"))
    for code, (model, example) in doc["counterexamples"].items():
        keys(example, ("samples_s", "phase", "angle_upper"))
        p, _, k, z, _ = models[model]
        threshold = z if code == "0123" else k
        y = Q(example["angle_upper"], S)
        need(forward(y, True)[1] < threshold, "counterexample fails")
        for i, offset in zip(code, example["samples_s"], strict=True):
            need(abs(offset) <= 420, "sample not always in interval")
            at = 2 * (TIMES[int(i)] + offset) / p + Q(example["phase"])
            need(quotient(at) + q.get("0" + i, 0) <= y, "incorrect phase")
    more = doc["extended"]
    keys(
        more,
        (
            "origin",
            "model",
            "witness_023",
            "witness_0123",
            "largest_proved_integer_half_window_s",
            "minimum_events_at_600s",
            "minimum_events_at_780s",
        ),
    )
    need(
        more["origin"] == "first ray, positive tangent west"
        and more["model"] == "GM1.1"
        and more["largest_proved_integer_half_window_s"] == 745
        and more["minimum_events_at_600s"] == 4
        and more["minimum_events_at_780s"] is None,
        "wrong stress scope",
    )
    shifted(more["witness_023"], "023", 600, stars)
    shifted(more["witness_0123"], "0123", 746, stars)
    for code in ("01", "012", "013"):
        need(
            table["GM1.1"]["schedules"][code]["hidden_interval"] is not None,
            "missing witness",
        )
    return True


if __name__ == "__main__":
    verify(json.loads((HERE / "results.json").read_bytes()))
    print(
        "PASS 16 cases, eight schedules, independent period and projection bounds. At fixed input precision 745 s passes, 746 s fails. Field ABSTAIN."
    )
