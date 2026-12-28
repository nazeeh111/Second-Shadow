"""Certify the absolute lower-bound threshold without using inverse angles."""

import hashlib
import json
from fractions import Fraction as Q
from pathlib import Path

from . import check as c

HERE = Path(__file__).resolve().parent
M = 10**6
ORIGIN = "5ce67490bc3ec7d9565922f7bda664cf4e80ba8f"
EVIDENCE = {
    "threshold-plan.md": "d784e14fc4fd347f24c3fa0ebb9a9300345bf7c147fb4d86cbc8fba1c9ab6055",
    "solve.py": "b05fd34e8fa595b718ea0f8330a4e173f1542423ce0fb2c2c32593a3fe29fda9",
    "check.py": "00779a8d92acddf08ae6b4c2914546b435b6cec6c7b49ceda6efae0e91e4347e",
    "times.json": "6d6a31275325101008347f2ac398603b2557e346b9ab68705fc60f65cbf88952",
}


def verify_cutoff(row, models, wide, gap):
    A2, B2, p, q = models["GM1.2"]
    c.check(
        models["GM3.2"] == (A2, B2, p, q) and all(x[0] <= A2 for x in models.values()),
        "wrong outer label",
    )
    a, b = row["infimum_mm"]
    c.check(
        type(a) is type(b) is int and 0 < a and b == a + 1 and b * b < M * M * A2,
        "adjacent endpoints",
    )
    low, high = Q(a, M), Q(b, M)
    H = Q(gap, 1000)
    n = int(not wide)
    lead = 900 if wide else 26172
    # Work directly from the proposed witness, not from a selected
    # optimization branch. s is its largest distance from turn n.
    s = max(n - 2 * (lead - 601) / q, 2 * (lead + 601) / p - n)
    c.check(0 < s < Q(1, 2) and c.LO <= lead <= c.HI, "witness cell")
    c.check(
        not c.supports(A2, B2, low, H, s) and c.supports(A2, B2, high, H, s),
        "does not straddle",
    )
    # At every candidate half-turn the best possible open interval for
    # offset STRICTLY less than s is empty even for real-valued times.
    # Intersect with the closed domain. Equality at an endpoint cannot
    # meet a strict bound.
    c.check(2 * (c.HI + 601) / p < 12, "upper turn bound")
    for k in range(13):
        first = (k - s) * q / 2 + 601
        last = (k + s) * p / 2 - 601
        c.check(
            first >= last or first >= c.HI or last <= c.LO, "better continuous lead"
        )
    # If the maximum-offset test passes at low on a nonlimiting
    # branch it still passes at any larger compatible lower bound.
    compatible = []
    for label, (a2, h2, p1, q1) in models.items():
        if a2 < low * low:
            continue
        c.check(a2 >= high * high, "compatibility change inside bracket")
        compatible.append(label)
        if label not in ("GM1.2", "GM3.2"):
            c.check(
                any(
                    c.supports(
                        a2,
                        h2,
                        low,
                        H,
                        max(i - 2 * (lead - 601) / q1, 2 * (lead + 601) / p1 - i),
                    )
                    for i in range(13)
                ),
                "additional limiting branch " + label,
            )
    c.check(
        0 < len(compatible) < 16
        and sorted(compatible) == row["compatible_at_threshold"],
        "wrong surviving labels",
    )
    cap = row["absolute_upper_mm"]
    c.check(
        type(cap) is int and cap > 0 and cap**2 == M**2 * A2, "incompatible observation"
    )
    expected = {
        "infimum_mm": [a, b],
        "absolute_upper_mm": cap,
        "strict_lower": True,
        "half_turn": n,
        "witness_lead_s": lead,
        "witness_UTC": c.iso(lead),
        "phase_offset_pi": [s.numerator, s.denominator],
        "compatible_at_threshold": sorted(compatible),
    }
    c.check(canonical(row) == canonical(expected), "wrong threshold or witness")


def canonical(data):
    return (json.dumps(data, sort_keys=True, indent=2) + "\n").encode()


def verify(raw):
    doc = c.sources()
    for path, sha in EVIDENCE.items():
        f = HERE / path
        c.check(
            not f.is_symlink() and hashlib.sha256(f.read_bytes()).hexdigest() == sha,
            "changed evidence",
        )
    data = json.loads(raw)
    panels = data["limits_by_extra_gap_m"]
    c.check(set(panels) == {"central", "expanded"}, "parameter panels")
    for key, table in panels.items():
        wide = key == "expanded"
        models = c.models(doc, wide)
        c.check(set(table) == {"0", "1600"}, "gap cases")
        for v, row in table.items():
            verify_cutoff(row, models, wide, int(v))
    expected = {
        "revision": ORIGIN,
        "sources": EVIDENCE,
        "event": 111934,
        "lead_domain_s": [c.LO, c.HI],
        "time_error_s": 1,
        "event_half_width_s": 600,
        "kind": "prospective_scalar_bound_only",
        "limiting_labels": ["GM1.2", "GM3.2"],
        "all_labels_possible": False,
        "measurements": 0,
        "decision": "ABSTAIN",
        "exclusions": [],
        "limits_by_extra_gap_m": panels,
    }
    c.check(raw == canonical(expected), "unsupported claim")


if __name__ == "__main__":
    verify((HERE / "limits.json").read_bytes())
    print(
        "All four strict thresholds bracketed. No better real lead. No observed positions. ABSTAIN."
    )
