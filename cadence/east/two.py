"""Exact two-star clearance for 30 December 2026, conditional on the stated elements.

One phase, pole, relative radius and period apply to both events. This program
bounds a geometric margin. It never converts that margin to a detection rate.
"""

import argparse
import hashlib
import json
from fractions import Fraction as Q
from functools import lru_cache
from math import comb, factorial
from pathlib import Path

from epochs.geometry import HIGH, LOW, S, bracket, ensure

from ..compare import clock, models

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
FILE = HERE / "two.json"
SOURCE = (
    "cadence/east/plan.md",
    "cadence/east/forecast.json",
    "cadence/east/chart.json",
    "cadence/targets.json",
    "epochs/chart.json",
    "event.json",
    "dr4-protocol.json",
    "gaia/scales.json",
)
MS = 10**6  # mm per km and microseconds per second
HALVES = (0, 600, 780)
GOALS = ("protrude", "disjoint")


def enclose(l, r, n=MS):
    ensure(l <= r, "reversed enclosure")
    a, b = l * n // 1, -((-r * n) // 1)
    ensure(0 <= b - a <= 2, "widen numerical precision")
    return [a, b]


@lru_cache(None)
def angle(k):
    """Arcsine in half turns. All omitted coefficients are between zero and one."""
    ensure(0 < k < Q(3, 4), "threshold domain")
    count = 84
    v = sum(
        Q(comb(2 * j, j), 4**j * (2 * j + 1)) * k ** (2 * j + 1) for j in range(count)
    )
    return v / HIGH, (v + k ** (2 * count + 1) / (1 - k * k)) / LOW


@lru_cache(None)
def sin_bound(t, upper):
    ensure(0 <= t <= Q(1, 4), "sine domain")
    arg = t * (HIGH if upper else LOW)
    return sum(
        (-1) ** j * arg ** (2 * j + 1) / factorial(2 * j + 1)
        for j in range(11 if upper else 10)
    )


def sense(g, interval, delta):
    """Certify a single affine branch in inverse period, with no grid."""
    p0, p1 = interval
    ensure(0 < p0 <= p1 and 0 < delta[0] <= delta[1], "interval")
    wmin = 2 * g / p1
    wmax = 2 * g / p0
    if Q(1, 2) < wmin <= wmax < 1 - delta[1]:
        return -1
    if 1 + delta[1] < wmin <= wmax < Q(3, 2):
        return 1
    raise ValueError(
        "split a different period range at its winding and sight-line branches"
    )


def margin(g, delta, h, p, k, axis):
    """At fixed period and radius the two event minima can be made equal."""
    residual = abs(2 * g / p - 1)
    t = [max(Q(0), (residual - d - 4 * h / p) / 2) for d in reversed(delta)]
    excess = [sin_bound(t[0], False) - k, sin_bound(t[1], True) - k]
    corners = [r * x for r in axis for x in excess]
    return min(corners), max(corners)


def goal(g, delta, periods, axis, k, sign):
    arc = angle(k)
    # A zero of the unclipped margin in h. Negative means failure at h=0.
    cuts = [
        tuple(
            p * (abs(2 * g / p - 1) - d - 2 * t) / 4
            for d, t in zip(reversed(delta), reversed(arc), strict=True)
        )
        for p in periods
    ]
    low = min(x[0] for x in cuts)
    high = min(x[1] for x in cuts)
    limit = enclose(low, high)
    ensure(
        low // 1 == high // 1 and low > low // 1, "integer tie needs extra precision"
    )
    terminal = low // 1 if low > 0 else None
    hs = sorted(
        set(HALVES + ((terminal, terminal + 1) if terminal is not None else ()))
    )
    scores = {}
    for h in hs:
        samples = [margin(g, delta, h, p, k, axis) for p in periods]
        lower = min(x[0] for x in samples)
        upper = min(x[1] for x in samples)
        # At these widths the signed residual is strictly positive.
        # Take the endpoint with the smallest projection, and give its
        # extremizing phase and offsets explicitly (angle in half turns).
        p = periods[0 if sign < 0 else -1]
        d = abs(2 * g / p - 1)
        ensure(0 <= h < g / 2 and d - delta[1] > 4 * h / p, "interior witness required")
        phi = bracket((delta[0] - d) / 2, (delta[1] - d) / 2)
        scores[str(h)] = {
            "margin_mm": enclose(lower, upper),
            "at_s": [sign * h, -sign * h],
            "period_ms": int(p * 1000),
            "phase_trillionths": phi,
        }
    if terminal is None:
        ensure(scores["0"]["margin_mm"][1] < 0, "zero half-width")
    else:
        ensure(
            scores[str(terminal)]["margin_mm"][0] > 0
            and scores[str(terminal + 1)]["margin_mm"][1] < 0,
            "terminal sign",
        )
    return {
        "radius_fraction": str(k),
        "zero_us": limit,
        "last_integer_s": terminal,
        "windows": scores,
    }


def sensitivity(g, delta):
    """Post-plan inverse question for the two duplicated GM small-moon rows."""
    k = dict(models())["GM1.1"][2]
    lo, hi = angle(k)
    result = {}
    for h in HALVES[1:]:
        numerator = 2 * g + 4 * h
        result[str(h)] = enclose(
            numerator / (1 - delta[0] - 2 * lo), numerator / (1 - delta[1] - 2 * hi)
        )
    return result


def collective(group):
    out = {}
    for kind in GOALS:
        item = {m: trial[kind] for m, trial in group.items()}
        changed = {}
        for h in map(str, HALVES):
            ms = {k: v["windows"][h]["margin_mm"] for k, v in item.items()}
            bounds = [min(z[j] for z in ms.values()) for j in (0, 1)]
            labels = sorted(k for k, v in ms.items() if v == bounds)
            ensure(
                labels and all(v == bounds or v[0] > bounds[1] for v in ms.values()),
                "uncertain limiter",
            )
            changed[h] = {
                "margin_mm": bounds,
                "limiting_models": labels,
                "nonpositive_models": sorted(k for k, v in ms.items() if v[1] <= 0),
            }
        limits = [r["last_integer_s"] for r in item.values()]
        out[kind] = {
            "windows": changed,
            "last_integer_s": None if None in limits else min(limits),
        }
    return out


def compute():
    ts, angles = clock()
    g = ts[3] - ts[2]
    ensure(g == 16817, "epoch mismatch")
    sep = angles[2, 3]
    delta = tuple(Q(q, 180 * S) for q in sep)
    groups = {}
    for treatment in ("nominal", "expanded"):
        group = {}
        for name, (p, e, k, l, a) in models():
            periods = (p - e, p + e) if treatment == "expanded" else (p,)
            ensure(
                all((r * 1000).denominator == 1 for r in periods), "period precision"
            )
            sign = sense(g, periods if len(periods) > 1 else (p, p), delta)
            # GM takes the least admissible orbital radius. For the DR4
            # area convention the radius in models() was rounded down.
            width = Q(1, S) if ".area_equivalent." in name else Q(0)
            axis = (a, a + width)
            group[name] = {
                "axis_trillionths_km": enclose(*axis, n=S),
                "poles_included": "all",
                "coplanar_witness_sense": sign,
                "period_ms": [int(t * 1000) for t in periods],
                "protrude": goal(g, delta, periods, axis, k, sign),
                "disjoint": goal(g, delta, periods, axis, l, sign),
            }
        ensure(len(group) == 16, "labels")
        groups[treatment] = {"models": group, "full_family": collective(group)}
    return {
        "scope": "Minimum over fixed models of the better of the two whole-window clearances.",
        "units": "Signed mm and microsecond enclosures describe arithmetic only.",
        "source": {
            p: hashlib.sha256((ROOT / p).read_bytes()).hexdigest() for p in SOURCE
        },
        "stars": ["3376075917951396096", "TYC 1340-02064-1"],
        "reference_utc": ["2026-12-30T15:57:13Z", "2026-12-30T20:37:30Z"],
        "gap_s": int(g),
        "ray_angle_trillionths_deg": sep,
        "groups": groups,
        "post_plan_GM1.1_GM3.1_protrusion_period_floor_us": sensitivity(g, delta),
        "decision": "ABSTAIN",
        "exclusions": [],
        "field_validation": "PENDING",
    }


def encode(out):
    return (json.dumps(out, sort_keys=True, indent=2) + "\n").encode("ascii")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--write", action="store_true", help="create the certificate if absent"
    )
    out = compute()
    data = encode(out)
    if parser.parse_args().write and not FILE.exists():
        FILE.open("xb").write(data)
    ensure(FILE.read_bytes() == data, "different two-event result")
    for band, group in out["groups"].items():
        for k, v in group["full_family"].items():
            print(
                band,
                k,
                v["last_integer_s"],
                [w["margin_mm"] for w in v["windows"].values()],
            )
    print("Two-star geometry only. ABSTAIN")
