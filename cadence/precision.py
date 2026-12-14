"""Bracket the chart-vs-table epoch and certify its effect without changing the freeze."""

import argparse
import json
from datetime import datetime, timedelta
from fractions import Fraction as Q
from hashlib import sha256
from itertools import combinations
from math import isqrt

from epochs.geometry import HIGH, LOW, angle, sin_cos

from . import check, compare
from .check import HERE, S, need

LOCKS = {
    "results.json": "b7e69bf516e445fc769b9526a98cf4ac2f98edf9e662935e09d4a3ea4bc1d904",
    "chart.json": "8a037f9c76c148fbcd955e5390f482357026ee99794141a0a330ea3d5fd1e6e3",
    "visibility-plan.md": "8f97d84e66d2637cd3ba468cb306baa749d9fa8567f5878e1bc3de80416c4b0f",
}
PATH = HERE / "precision.json"


def sources():
    for key, lock in LOCKS.items():
        need(
            sha256((HERE / key).read_bytes()).hexdigest() == lock,
            "different calendar source",
        )
    result, chart, table = [
        json.loads((HERE / k).read_bytes())
        for k in ("results.json", "chart.json", "targets.json")
    ]
    offsets = []
    for k in ("gm23", "gm30"):
        item = chart[k]
        need(
            item["table"] == table[k]["reference"] and item["page"] == table[k]["url"],
            "unmatched event",
        )
        t = datetime.fromisoformat(item["printed"]) - datetime.fromisoformat(
            item["table"]
        )
        offsets.append(Q(t // timedelta(microseconds=1), 10**6))
    need(offsets == [Q(4, 5), 0], "changed chart times")
    return result, chart, offsets[0]


def component(x, sine=False):
    """Return outward fractions for a small signed angle in degrees."""
    need(abs(x) < 28, "unexpected component")
    u, v = (LOW, HIGH) if sine else (HIGH, LOW)
    lo = sin_cos(abs(x) * u / 180, int(sine), False)
    hi = sin_cos(abs(x) * v / 180, int(sine), True)
    return (-hi, -lo) if x < 0 and sine else (lo, hi)


def squared(star, first, t, witness):
    """Cartesian west-tangent orbit, using an interval cosine of the separation."""
    lon0, dec0 = angle(first)
    lon, dec = angle(star)
    theta = Q(witness["phase_deg"]) + t / (10 * Q(witness["hours"]))
    theta -= 180 * round(theta / 180)
    # The stellar tangent component is positive for the four sight lines.
    need(lon <= lon0, "wrong direction")
    c = component(theta)
    s = component(theta, True)
    w = [component(dec)[j] * component(lon0 - lon, True)[j] for j in (0, 1)]
    d = [
        component(dec0, True)[j] * component(dec, True)[j]
        + component(dec0)[j] * component(dec)[j] * component(lon0 - lon)[j]
        for j in (0, 1)
    ]
    q = [a * b for a in s for b in w]
    dot = (c[0] * d[0] + min(q), c[1] * d[1] + max(q))
    need(0 < dot[0] <= dot[1] <= 1, "invalid spherical projection")
    return 1 - dot[1] ** 2, 1 - dot[0] ** 2


def signed_mm(sq):
    # R-r = 17.30 km, a = 56.82 km. Retain an integer bound on the margin.
    x = sq * 56_820_000**2
    return 17_300_000 - isqrt(x.numerator // x.denominator) - 1


def boundary(sample, dt):
    need(
        sample["orbit"] == "GM1.1" and Q("12.25") <= Q(sample["hours"]) <= Q("16.83"),
        "period",
    )
    need(
        len(sample["seconds"]) == 4
        and all(type(t) is int and abs(t) <= 745 for t in sample["seconds"]),
        "sample times",
    )
    stars = check.rays()
    margins = []
    for i, (t, x) in enumerate(zip(check.TIMES, sample["seconds"], strict=True)):
        offset = Q(x) + (dt if i == 1 else 0)
        lo, hi = squared(stars[i], stars[0], t + offset, sample)
        other = check.direction(sample, i, offset, stars)
        # Two enclosures at sub-mm precision from independent series.
        a, b, third = map(signed_mm, (lo, hi, other))
        need(a == b == third, "roundoff near millimetre boundary")
        margins.append(b)
    return margins


def revised_schedule(cases, code, dt):
    epochs, brackets = compare.clock()
    ids = list(map(int, code))
    before = cases["GM1.1"]["schedules"][code]["hidden_interval"]
    row = {}
    if before:
        width = before["width"]
        if "1" in code:
            # A later event advances the same phase. Trim only the upper end.
            period = Q(before["period_hours"]) * 3600
            width -= compare.ceil(2 * dt / period)
        need(width > S // 20, "no longer exceeds five percent")
        row["hidden"] = [int(Q(before["period_hours"]) * 10**6), width // 10**8]
    worst = None
    for name, (p, e, k, z, radius) in compare.models():
        value = 0
        for i, j in combinations(ids, 2):
            q = Q(brackets[i, j][1], 180 * S)
            pad = Q(780) + (dt / 2 if 1 in (i, j) else 0)
            x = compare.lower(p, epochs[j] - epochs[i], q, pad)
            check.projection(x, q, epochs[j] - epochs[i], p, pad)
            value = max(value, x)
        mm = max(0, (Q(value, S) - k) * radius * 10**6 // 1)
        worst = mm if worst is None else min(worst, mm)
        need(
            (mm > 0) == cases[name]["schedules"][code]["protrusion"],
            "a nominal verdict changed",
        )
    row["floor"] = worst // 10000
    return row


def proof():
    report, chart, dt = sources()
    check.verify(report)
    old = report["extended"]["largest_proved_integer_half_window_s"]
    need(old == 745 and 744 + dt <= old, "window containment")
    trial = chart["witness"]
    a = boundary(trial, 0)
    b = boundary(trial, dt)
    need(a[1] < 0 and min(b) > 0, "failed discriminating witness")
    return {
        "sources": LOCKS,
        "decision": "ABSTAIN",
        "forecast_changed": False,
        "table_limit_s": old,
        "joint_limit_s": 744,
        "chart_limit_s": 744,
        "chart_shift_tenths_s": int(dt * 10),
        "witness": trial,
        "table_margin_mm_floor": a,
        "chart_margin_mm_floor": b,
        "calendar": {
            code: revised_schedule(report["models"], code, dt) for code in check.SETS
        },
    }


def checked(write=False):
    document = proof()
    body = (json.dumps(document, sort_keys=True, indent=2) + "\n").encode()
    if write:
        with PATH.open("xb") as f:
            f.write(body)
    need(PATH.read_bytes() == body, "different time sensitivity")
    return document


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--write", action="store_true")
    r = checked(ap.parse_args().write)
    print(
        "Table", r["table_margin_mm_floor"], "Chart", r["chart_margin_mm_floor"], "mm"
    )
    print("PASS 744 s common, 745 s table only. Field ABSTAIN.")
