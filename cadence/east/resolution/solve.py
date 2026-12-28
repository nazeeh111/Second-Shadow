"""Full sets of prospective measurement times under a scalar separation bound."""

import argparse
import hashlib
import json
from datetime import datetime, timedelta
from fractions import Fraction as F
from functools import cache
from math import ceil, floor, isqrt
from pathlib import Path

from epochs.geometry import HIGH, LOW, ensure

from ..earth import solve as earth

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
RESULT = HERE / "times.json"
REV = "247b50d68a03694729c55a771578194389b67f5f"
PINS = {
    "cadence/east/resolution/plan.md": "bc5867ef6689bcba6215b45464f1c2e4b89bf42f56f9c965d54f6d434f6c06c2",
    "cadence/east/earth/solve.py": "e00f164b0b90cb4f28afa4ddda393ea729966e1667b75ddd8a952c903449aa39",
    "epochs/geometry.py": "1c16bff38f58ebbf51a36ab274834a60d062dec3b7cd0fc5a31e7d0e9ac8d888",
}
KM = (30, 50, 70, 75, 90, 120, 200, 300, 500, 1000)
START, END = 900, 129600
PAD = 601
SECOND = datetime.fromisoformat("2026-12-30T15:57:13Z")
UNIT = 10**19
GROUPS = ("GM2.1 only", "small GaiaMoons", "DR4", "all")


def fixed():
    for name, h in PINS.items():
        p = ROOT / name
        ensure(
            not p.is_symlink() and hashlib.sha256(p.read_bytes()).hexdigest() == h,
            "source changed " + name,
        )
    return earth.inputs()


def sqrt_bounds(x):
    ensure(x >= 0, "negative radicand")
    q = isqrt((x * UNIT**2) // 1)
    return F(q, UNIT), F(q + 1, UNIT)


def small_atan(x):
    ensure(0 <= x <= F(1, 2), "atan argument")
    power = x
    total = F(0)
    for i in range(28):
        total += power / (2 * i + 1)
        power *= -x * x
    return total, total + power / 57


def inverse(x):
    """Enclose arcsin(x) by the half-angle atan and alternating series."""
    ensure(0 <= x <= 1, "sine argument")
    low, high = sqrt_bounds(1 - x * x)

    def bound(v, upper):
        v = F(ceil(v * UNIT) if upper else floor(v * UNIT), UNIT)
        if v <= F(1, 2):
            return small_atan(v)[upper]
        y = (1 - v) / (1 + v)
        pi = HIGH if upper else LOW
        return pi / 4 - small_atan(y)[not upper]

    return 2 * bound(x / (1 + high), False), 2 * bound(x / (1 + low), True)


@cache
def tolerance(A, H, D):
    # H, D and A apply to a single radius convention, in km.
    ensure(0 < H < D <= A, "threshold order")
    l, u = inverse(F(D) / A)
    a, b = inverse(H / A)
    return (l - b) / HIGH, (u - a) / LOW


def bands(delta, pmin, pmax, first=START, last=END):
    """Open half-orbit bins, converted to inclusive whole seconds."""
    ensure(0 < delta < F(1, 2) and PAD < first <= last and 0 < pmin <= pmax, "domain")
    result = []
    for n in range(ceil(2 * (last + PAD) / pmin) + 1):
        # n=0 has a negative lower edge before the domain.
        lo = (n - delta) * pmax / 2 + PAD
        hi = (n + delta) * pmin / 2 - PAD
        left = max(first, floor(lo) + 1)
        right = min(last, ceil(hi) - 1)
        if left <= right:
            if result and result[-1][1] + 1 >= left:
                result[-1][1] = right
            else:
                result.append([left, right])
    return result


def allowed(R, ratio, k, pmin, pmax, gap, d):
    rlo, rhi = R
    a, b = k * rlo, k * rhi
    h, j = (1 + ratio) * rlo + gap, (1 + ratio) * rhi + gap
    ensure(b * 2 * HIGH / pmin + earth.W + F("14.95") < 16, "speed")
    if d > b:
        return None
    ensure(d <= a, "ambiguous consistency")
    if d <= h:
        return []
    ensure(d > j, "uncertain tangency")
    # Extremes may be taken independently. The tolerance decreases with
    # H and with A for fixed 0<H<D<=A. Round them outward before use.
    inner = tolerance(b, j, d)[0]
    outer = tolerance(a, h, d)[1]
    inside = bands(inner, pmin, pmax)
    ensure(inside == bands(outer, pmin, pmax), "unresolved integer boundary")
    return inside


def intersect(lists):
    result = [[START, END]]
    for part in lists:
        result = [
            [max(a, x), min(b, y)]
            for a, b in result
            for x, y in part
            if max(a, x) <= min(b, y)
        ]
    return result


def stamp(lead):
    return (SECOND - timedelta(seconds=lead)).strftime("%Y-%m-%dT%H:%M:%SZ")


def times(ranges):
    if ranges is None:
        return None
    return [[a, b, stamp(b), stamp(a)] for a, b in ranges]


def cases(doc, expanded):
    base = dict(earth.models(doc, False))
    current = dict(earth.models(doc, expanded))
    ensure(
        len(current) == 16
        and set(current) == doc["cadence/east/forecast.json"]["nominal_ppb"].keys(),
        "missing model",
    )
    return {key: (*v, 2 * base[key][3] - v[3]) for key, v in current.items()}


def groups(names):
    return dict(
        zip(
            GROUPS,
            (
                ["GM2.1"],
                sorted(k for k in names if k.startswith("GM") and k.endswith(".1")),
                sorted(k for k in names if k.startswith("DR4.")),
                sorted(names),
            ),
            strict=True,
        )
    )


def experiment(catalog, d, gap):
    table = {key: allowed(*case, gap, d) for key, case in catalog.items()}
    group_results = {}
    for label, keys in groups(table).items():
        remaining = [k for k in keys if table[k] is not None]
        spans = intersect([table[k] for k in remaining]) if remaining else None
        group_results[label] = {
            "compatible": remaining,
            "all_retained": len(remaining) == len(keys),
            "windows": times(spans),
        }
    return {"labels": {k: times(v) for k, v in table.items()}, "groups": group_results}


def build():
    doc = fixed()
    runs = {}
    for kind, wide in (("central", False), ("expanded", True)):
        models = cases(doc, wide)
        runs[kind] = {
            str(d): {str(gap): experiment(models, d, F(gap, 1000)) for gap in (0, 1600)}
            for d in KM
        }
    return {
        "event": 111934,
        "time": stamp(0),
        "plan_revision": REV,
        "sources": {**PINS, **earth.PINS},
        "lead_s": [START, END],
        "event_half_width_s": 600,
        "time_error_s": 1,
        "max_speed_kms": 16,
        "columns": ["least_lead_s", "greatest_lead_s", "first_UTC", "last_UTC"],
        "index": ["parameter_range", "separation_lower_km", "extra_gap_m"],
        "meaning": "null means incompatible. An empty list means compatible with no certified leads.",
        "hypothetical": True,
        "measurements": 0,
        "field_credit": False,
        "exclusions": [],
        "decision": "ABSTAIN",
        "runs": runs,
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--record", action="store_true")
    p.add_argument("--lower-km", type=int, choices=KM, default=70)
    p.add_argument("--gap-m", type=int, choices=(0, 1600), default=1600)
    p.add_argument("--central", action="store_true")
    p.add_argument("--label", help="show a single label instead of the four groups")
    args = p.parse_args()
    result = build()
    body = (json.dumps(result, separators=(",", ":"), sort_keys=True) + "\n").encode()
    if args.record:
        with RESULT.open("xb") as f:
            f.write(body)
    ensure(RESULT.read_bytes() == body, "different measurement windows")
    scenario = "central" if args.central else "expanded"
    selection = result["runs"][scenario][str(args.lower_km)][str(args.gap_m)]
    print("111934 hypothetical measurement UTC only. No field evidence. ABSTAIN.")
    print(scenario, "lower bound", args.lower_km, "km. Extra gap", args.gap_m, "m.")

    def show(choices):
        if choices is None:
            print("  Incompatible with this hypothetical bound.")
        elif not choices:
            print("  No guaranteed window.")
        else:
            for a, b, x, y in reversed(choices):
                print(" ", x, "through", y, "UTC. Lead", a, "to", b, "seconds.")

    if args.label:
        if args.label not in selection["labels"]:
            p.error("unknown solution label")
        print(args.label)
        show(selection["labels"][args.label])
    else:
        for key in GROUPS:
            group = selection["groups"][key]
            print(
                key,
                len(group["compatible"]),
                "compatible. All labels retained",
                group["all_retained"],
            )
            show(group["windows"])


if __name__ == "__main__":
    main()
