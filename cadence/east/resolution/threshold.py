"""Sharp continuous threshold after seeing the finite distance grid."""

import argparse
import hashlib
import json
from fractions import Fraction as F
from math import ceil, floor

from epochs.geometry import HIGH, LOW, ensure, sin_cos

from . import solve as s

HERE = s.HERE
FILE = HERE / "limits.json"
PIN = "5ce67490bc3ec7d9565922f7bda664cf4e80ba8f"
SOURCES = {
    "threshold-plan.md": "d784e14fc4fd347f24c3fa0ebb9a9300345bf7c147fb4d86cbc8fba1c9ab6055",
    "times.json": "6d6a31275325101008347f2ac398603b2557e346b9ab68705fc60f65cbf88952",
    "solve.py": "b05fd34e8fa595b718ea0f8330a4e173f1542423ce0fb2c2c32593a3fe29fda9",
    "check.py": "00779a8d92acddf08ae6b4c2914546b435b6cec6c7b49ceda6efae0e91e4347e",
}
MILLION = 10**6


def best(p, q):
    # For half-turn n>0 the unconstrained least maximum occurs
    # where the extreme angular offsets are equal and opposite.
    initial = 2 * (s.START + s.PAD) / p
    recurrent = (q - p + 4 * s.PAD) / (p + q)
    when = (p * q - s.PAD * (q - p)) / (p + q)
    if initial <= recurrent:
        return 0, s.START, initial
    ensure(when.denominator == 1 and s.START <= when <= s.END, "grid witness")
    return 1, int(when), recurrent


def enclose(a, h, u):
    """Enclose the infimum H cos(pi u) + sqrt(A^2-H^2) sin(pi u)."""
    lo = u * LOW
    hi = u * HIGH
    ensure(0 < lo <= hi < F(1, 2), "angle bound")
    z, w = s.sqrt_bounds(a * a - h * h)
    c, d = sin_cos(hi, 0, False), sin_cos(lo, 0, True)
    v, y = sin_cos(lo, 1, False), sin_cos(hi, 1, True)
    ensure(h < a * c, "even the largest distance cannot separate")
    left = MILLION * (h * c + z * v)
    right = MILLION * (h * d + w * y)
    ensure(
        floor(left) + 1 == ceil(right)
        and left.denominator > 1
        and right.denominator > 1,
        "indeterminate threshold",
    )
    return floor(left), ceil(right)


def threshold(models, gap):
    focus = models["GM1.2"]
    ensure(focus == models["GM3.2"], "duplicate not preserved")
    (r, same), ratio, k, p, q = focus
    A = k * r
    H = (1 + ratio) * r + gap
    ensure(
        r == same and all(x[0][1] * x[2] <= A for x in models.values()), "largest orbit"
    )
    n, witness, error = best(p, q)
    a, b = enclose(A, H, error)
    low, high = F(a, MILLION), F(b, MILLION)
    remain = []
    for name, case in models.items():
        if case[0][1] * case[2] < low:
            continue
        ensure(case[0][0] * case[2] >= high, "ambiguous compatibility at threshold")
        remain.append(name)
        D = high if name in ("GM1.2", "GM3.2") else low
        spans = s.allowed(*case, gap, D)
        ensure(any(x <= witness <= y for x, y in spans), "other limiting case " + name)
    ensure(not s.allowed(*focus, gap, low), "lower bracket unexpectedly works")
    ensure(len(remain) < len(models), "no filtering")
    return {
        "infimum_mm": [a, b],
        "absolute_upper_mm": int(A * MILLION),
        "strict_lower": True,
        "half_turn": n,
        "witness_lead_s": witness,
        "witness_UTC": s.stamp(witness),
        "phase_offset_pi": [error.numerator, error.denominator],
        "compatible_at_threshold": sorted(remain),
    }


def report():
    for file, h in SOURCES.items():
        p = HERE / file
        ensure(
            not p.is_symlink() and hashlib.sha256(p.read_bytes()).hexdigest() == h,
            "source " + file,
        )
    doc = s.fixed()
    results = {}
    for panel in ("central", "expanded"):
        models = s.cases(doc, panel == "expanded")
        results[panel] = {
            str(gap): threshold(models, F(gap, 1000)) for gap in (0, 1600)
        }
    return {
        "revision": PIN,
        "sources": SOURCES,
        "event": 111934,
        "limits_by_extra_gap_m": results,
        "lead_domain_s": [900, 129600],
        "time_error_s": 1,
        "event_half_width_s": 600,
        "kind": "prospective_scalar_bound_only",
        "limiting_labels": ["GM1.2", "GM3.2"],
        "all_labels_possible": False,
        "measurements": 0,
        "decision": "ABSTAIN",
        "exclusions": [],
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--record", action="store_true")
    opts = p.parse_args()
    result = report()
    raw = (json.dumps(result, sort_keys=True, indent=2) + "\n").encode()
    if opts.record:
        with FILE.open("xb") as f:
            f.write(raw)
    ensure(raw == FILE.read_bytes(), "different threshold calculation")
    for case, table in result["limits_by_extra_gap_m"].items():
        for gap, row in table.items():
            print(
                case,
                gap,
                "m, open cutoff in mm",
                row["infimum_mm"],
                row["witness_UTC"],
                len(row["compatible_at_threshold"]),
                "compatible labels",
            )
    print(hashlib.sha256(raw).hexdigest(), "ABSTAIN.")


if __name__ == "__main__":
    main()
