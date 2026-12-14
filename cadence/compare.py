"""Certify projection lower bounds and search continuous period intervals.

Angular variables are in half turns. No gridding in time, period or pole.
"""

import argparse
import datetime as dt
import json
from fractions import Fraction as F
from functools import lru_cache
from hashlib import sha256
from itertools import combinations, product
from math import comb, factorial, isqrt
from pathlib import Path

from epochs.geometry import HIGH, LOW, S, bracket, ensure, separation

HERE = Path(__file__).resolve().parent
RFC = HERE.parent
NAMES = ("gm21", "gm23", "gm30", "india")
SOURCE = (
    "event.json",
    "forecast.json",
    "protocol.md",
    "dr4-protocol.json",
    "epochs/chart.json",
    "cadence/plan.md",
    "cadence/targets.json",
)
PAIR = tuple(combinations(range(4), 2))


def read(s):
    return json.loads((RFC / s).read_text(), parse_float=F)


def floor(x):
    return x * S // 1


def ceil(x):
    return -floor(-x)


def clock():
    first = read("event.json")
    last = read("epochs/chart.json")
    study = read("cadence/targets.json")
    d = dt.datetime.fromisoformat
    base = d(first["ca_utc"])
    start, stop = map(d, last["span"])
    dates = (
        [base]
        + [d(study[n]["reference"]) for n in NAMES[1:3]]
        + [start + (stop - start) / 2]
    )
    delta = [F((p - base) // dt.timedelta(microseconds=1), 10**6) for p in dates]
    rays = (
        [first["icrf"]]
        + [study[n]["astrometric"] for n in NAMES[1:3]]
        + [last["astrometric"]]
    )
    ensure(
        study["half_window_s"] == last["half_window_s"] == 600
        and study["extra_shift_s"] == 180,
        "window",
    )
    return delta, {
        (i, j): bracket(*(180 * t for t in separation(rays[i], rays[j])))
        for i, j in PAIR
    }


def models():
    # (period, error) in seconds, (primary - secondary, primary + secondary)/axis
    # and a conservative lower bound on the physical axis in km.
    e = read("event.json")
    r = e["primary_km"] / 2
    for row in e["windows"]:
        for branch, index in enumerate((4, 8), 1):
            q = row[index + 2] / 2
            a = max(r + q + 1, row[index] - row[index + 1])
            yield (
                f"GM{row[0]}.{branch}",
                (3600 * row[1], 3600 * row[2], (r - q) / a, (r + q) / a, a),
            )
    g = read("dr4-protocol.json")
    error = read("cadence/targets.json")["dr4_period_error_h"]
    for i, (ratio, s) in enumerate(
        zip(g["ratios"], g["relative_radii"], strict=True), 1
    ):
        for j, p in enumerate(g["periods_h"], 1):
            for conv in ("primary", "area_equivalent"):
                a = g["primary_radius_km"] * s
                if conv == "area_equivalent":
                    a = F(isqrt(a * a * S * S // (1 + ratio * ratio)), S)
                yield (
                    f"DR4.{i}.{conv}.{j}",
                    (
                        p * 3600,
                        F(error[j - 1]) * 3600,
                        (1 - ratio) / s,
                        (1 + ratio) / s,
                        a,
                    ),
                )


@lru_cache(None)
def cap(k):
    """Tight outward rounding of the angular radius for full containment."""
    ensure(0 <= k <= F(1, 3), "arc outside scope")
    z = sum(F(comb(2 * j, j), 4**j * (2 * j + 1)) * k ** (2 * j + 1) for j in range(21))
    return bracket(z / HIGH, (z + k**43 / (1 - k * k)) / LOW)


def norm(x):
    return abs(x - ((x + F(1, 2)) // 1))


@lru_cache(None)
def sine_lower(x):
    ensure(0 <= x <= F(1, 4), "projection domain")
    return sum(
        (-1) ** j * (LOW * x) ** (2 * j + 1) / factorial(2 * j + 1) for j in range(8)
    )


def lower(p, g, q, pad):
    # In this pair, at least one direction stays this far from its
    # respective sight line for the whole of its own enlarged interval.
    residual = norm(2 * g / p)
    radius = max(F(0), (residual - q - 4 * pad / p) / 2)
    return floor(sine_lower(radius))


def intersect(left, right):
    return [
        (max(a, c), min(b, d))
        for a, b in left
        for c, d in right
        if max(a, c) <= min(b, d)
    ]


def forbidden(span, gap, budget, allowance):
    # A possible simultaneous obstruction requires
    # |gap * frequency - integer| <= budget + allowance * frequency.
    ensure(gap > allowance and budget >= 0, "invalid geometric band")
    return [
        ((n - budget) / (gap + allowance), (n + budget) / (gap - allowance))
        for n in range(int(span[1] * (gap + allowance) + budget) + 1)
    ]


def outer(period, error, times, q, which, alpha, pad):
    span = (2 / (period + error), 2 / (period - error))
    parts = [span]
    for i, j in combinations(which, 2):
        parts = intersect(
            parts, forbidden(span, times[j] - times[i], 2 * alpha + q[i, j], 2 * pad)
        )
        if not parts:
            break
    return sorted([floor(2 / b / 3600), ceil(2 / a / 3600)] for a, b in parts)


def witness(period, error, times, q, which, alpha, pad):
    # A plane through the first sight line. Charge the ENTIRE separation
    # to the next line. This is sufficient regardless of the choice of node.
    near, far = 2 / (period + error), 2 / (period - error)
    width = F("0.050001")
    sky = {i: (q[0, i] if i else F(0)) for i in which}
    if 2 * (alpha - pad * near) < width:
        return None
    possible = [
        range(max(0, int(near * times[i]) - 1), int(far * times[i]) + 3)
        for i in which[1:]
    ]
    best = None
    for ks in product(*possible):
        turns = dict(zip(which, (0, *ks), strict=True))
        lo, hi = near, far
        for i, j in product(which, repeat=2):
            slope = times[j] - times[i] + 2 * pad
            intercept = turns[j] - turns[i] + 2 * alpha - sky[i] - sky[j] - width
            ensure(slope != 0, "equal-time degenerate constraint")
            if slope > 0:
                hi = min(hi, intercept / slope)
            else:
                lo = max(lo, intercept / slope)
            if lo > hi:
                break
        if lo > hi:
            continue
        # Prefer short decimal witnesses strictly inside the feasible range.
        hours = (1 / lo + 1 / hi) / 3600
        period_h = F(round(hours * 10**6), 10**6)
        freq = 2 / (period_h * 3600)
        if not lo <= freq <= hi:
            freq = (lo + hi) / 2
            period_h = 2 / freq / 3600
        left = max(
            turns[i] - freq * times[i] - alpha + sky[i] + pad * freq for i in which
        )
        right = min(
            turns[i] - freq * times[i] + alpha - sky[i] - pad * freq for i in which
        )
        inside = (ceil(left), floor(right))
        score = inside[1] - inside[0]
        ensure(score > S // 20, "thin witness")
        if best is None or score > best["width"]:
            best = {
                "period_hours": str(period_h),
                "start": inside[0],
                "end": inside[1],
                "width": score,
            }
    return best


def missed_at_one_time(times, q, indices, m, x, shifts):
    p = m[0]
    # Explicit phase in a plane containing the first sight line.
    # These offsets remain inside even if any interval centre slips by 180 s.
    theta = max(
        norm(x + 2 * (times[i] + s) / p) + (q[0, i] if i else 0)
        for i, s in zip(indices, shifts, strict=True)
    )
    ensure(theta < F(1, 3) and max(map(abs, shifts)) <= 420, "outside witness scope")
    return {"phase": str(x), "samples_s": list(shifts), "angle_upper": ceil(theta)}


def report():
    times, brackets = clock()
    q = {k: F(b, 180 * S) for k, (a, b) in brackets.items()}
    cases = dict(models())
    all_results = {}
    for key, (p, e, k, z, am) in cases.items():
        a, b = cap(k)
        bounds = {}
        for i, j in PAIR:
            gap = times[j] - times[i]
            bounds[str(i) + str(j)] = [
                lower(p, gap, q[i, j], pad) for pad in (600, 780)
            ]
        scenarios = {}
        for code in range(8):
            indices = [0] + [i for i in range(1, 4) if code & (1 << (i - 1))]
            # Use each pair to bound the maximum across event windows.
            # The pair may differ between the model rows.
            ratio = F(
                max(
                    (bounds[str(i) + str(j)][1] for i, j in combinations(indices, 2)),
                    default=0,
                ),
                S,
            )
            viable = outer(p, e, times, q, indices, F(b, S), 780)
            inner = witness(p, e, times, q, indices, F(a, S), 780) if viable else None
            scenarios["".join(map(str, indices))] = {
                "protrusion": ratio > k,
                "disjoint": ratio > z,
                "positive_excess_mm": max(0, (ratio - k) * am * 10**6 // 1),
                "possible_periods_h": viable,
                "hidden_interval": inner,
            }
        all_results[key] = {
            "possible_four_at_745s_h": outer(
                p, e, times, q, [0, 1, 2, 3], F(b, S), 745
            ),
            "containment_radius": [a, b],
            "pair_projections": bounds,
            "schedules": scenarios,
        }
    samples = {
        "0": ["GM2.1", missed_at_one_time(times, q, [0], cases["GM2.1"], F(0), [0])],
        "02": [
            "GM1.1",
            missed_at_one_time(times, q, [0, 2], cases["GM1.1"], F(16, 180), [0, 400]),
        ],
        "03": [
            "GM2.1",
            missed_at_one_time(times, q, [0, 3], cases["GM2.1"], F(-7, 180), [0, 0]),
        ],
        "0123": [
            "GM1.2",
            missed_at_one_time(
                times, q, [0, 1, 2, 3], cases["GM1.2"], F(11, 40), [-400, 0, 0, 400]
            ),
        ],
    }
    return {
        "frozen_field_verdict": "ABSTAIN",
        "new_exclusion": False,
        "forecast_changed": False,
        "inputs": {s: sha256((RFC / s).read_bytes()).hexdigest() for s in SOURCE},
        "scale": S,
        "time_tenths_s": [int(t * 10) for t in times],
        "labels": list(NAMES),
        "pair_angle_degrees": {f"{k[0]}{k[1]}": v for k, v in brackets.items()},
        "counterexamples": samples,
        "models": all_results,
        "extended": {
            "origin": "first ray, positive tangent west",
            "model": "GM1.1",
            "witness_023": {
                "hours": "12.4164",
                "phase_deg": "-22.29",
                "seconds": [590, -590, 590],
            },
            "witness_0123": {
                "hours": "12.49951",
                "phase_deg": "23.685",
                "seconds": [-746, 746, -746, 746],
            },
            "largest_proved_integer_half_window_s": 745,
            "minimum_events_at_600s": 4,
            "minimum_events_at_780s": None,
        },
    }


def encoded():
    return (
        json.dumps(report(), indent=2, sort_keys=True, allow_nan=False) + "\n"
    ).encode()


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check", action="store_true")
    if p.parse_args().check:
        ensure(encoded() == (HERE / "results.json").read_bytes(), "geometry drift")
        print(
            "Four predictions, eight schedules and sixteen family entries reproduced."
        )
    else:
        print(encoded().decode(), end="")
