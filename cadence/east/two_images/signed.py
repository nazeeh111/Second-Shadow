"""What two *signed* components can and cannot establish. All examples are artificial."""

import argparse
import json
import sys
from dataclasses import dataclass
from fractions import Fraction as Q
from math import ceil, floor, isqrt

from .check import (
    BANDS,
    DELTA,
    HERE,
    NEAR,
    PARAM,
    TICKS,
    N,
    catalog,
    edges,
    inputs,
    read,
    require,
    sha,
    turn,
    verify,
    verify_row,
)

MM = 10**6
COMMON = Q(1, 4)
SEPARATE = Q(1, 2)
LATE_PAIR = 1800
PLAN = "222b76566a3a80d7440c99abbcba47189ebfd87b"


@dataclass(frozen=True)
class Bound:
    lo: Q
    hi: Q

    def __post_init__(self):
        require(self.lo <= self.hi, "reversed interval")

    def __add__(self, other):
        b = box(other)
        return Bound(self.lo + b.lo, self.hi + b.hi)

    def __neg__(self):
        return Bound(-self.hi, -self.lo)

    def __sub__(self, other):
        return self + (-other)

    def __mul__(self, other):
        b = box(other)
        ends = [x * y for x in (self.lo, self.hi) for y in (b.lo, b.hi)]
        return Bound(min(ends), max(ends))

    def __truediv__(self, other):
        b = box(other)
        require(b.lo > 0, "nonpositive denominator")
        return self * Bound(Q(1) / b.hi, Q(1) / b.lo)

    def bracket(self, scale=MM):
        return [floor(self.lo * scale), ceil(self.hi * scale)]


def box(x):
    return x if isinstance(x, Bound) else Bound(Q(x), Q(x))


def trig(t, p):
    return tuple(Bound(Q(x - DELTA, N), Q(x + DELTA, N)) for x in turn(t, p))


def ambiguous(model):
    """Two indistinguishable components at both epochs, for every earlier real lead."""
    r2, fast, slow = model
    require(fast < slow and 4 * NEAR < fast and 10800 + NEAR < fast, "period domain")
    rows = []
    for lo, hi, m in ((1800, 2700, 1080), (2700, 10800, 820)):
        # The amplitude increases with lead and is largest at the fast endpoint.
        h = trig(Q(hi - NEAR, 2), fast)[0]
        amplitude = box(m) / h
        require(amplitude.hi**2 <= r2, "empty ambiguity witness")

        # The gap increases strictly with lead. See the derivative in the note.
        def scale(p, lo=lo):
            return trig(Q(lo + NEAR, 2), p)[0] / trig(Q(lo - NEAR, 2), p)[0]

        gap = (scale(slow) - scale(fast)) * m
        require(gap.lo > 8, "nonlinear obstruction not proved")
        rows.append(
            {
                "earlier_lead_s": [lo, hi],
                "equal_readings_km": m,
                "max_amplitude_mm": amplitude.bracket(),
                "minimum_gap_mm": gap.bracket(),
            }
        )
    return rows


def weights(lead, period):
    # At twice the recent lead the second weight is exactly one.
    if lead == 2 * NEAR:
        return trig(NEAR, period)[0] * 2, box(1)
    den = trig(lead - NEAR, period)[1]
    return trig(lead, period)[1] / den, trig(NEAR, period)[1] / den


def ceiling_root(x):
    n = isqrt(x * MM**2 // 1)
    return n + int(n * n < x * MM**2)


def support(model, lead, recent, early, common=COMMON, separate=SEPARATE):
    """No independence. The entire box must be realizable at the maximum radius."""
    r2, fast, slow = model
    require(
        fast <= slow
        and 2 * NEAR <= lead
        and 2 * (lead + NEAR) < fast
        and 4 * (lead - NEAR) < fast,
        "unsupported arc",
    )
    require(
        common >= 0 and separate >= 0 and recent * early > 0,
        "signed measurements required",
    )
    x, y = abs(recent), abs(early)
    budget = common + separate
    require(min(x, y) > budget, "ambiguous sign")
    c0, s1 = trig(lead - NEAR, fast)
    c1, s0 = trig(lead - NEAR, slow)
    require(0 < c0.lo <= c1.hi and 0 < s0.lo <= s1.hi, "angular quadrant")
    # Rotate the two harmonic coefficients to the more recent epoch.
    # This rectangle deliberately forgets that the bias is shared, only for
    # the amplitude upper bound. The displacement below retains the common bias.
    v = (
        Bound(y - budget, y + budget)
        - Bound(x - budget, x + budget) * Bound(c0.lo, c1.hi)
    ) / Bound(s0.lo, s1.hi)
    norm = (x + budget) ** 2 + max(v.lo**2, v.hi**2)
    if norm > r2:
        return None
    u, v = weights(lead, fast)
    a, b = weights(lead, slow)
    require(u.lo > v.hi > 0 and a.lo > b.hi > 0, "error signs")
    low = u * (x - common - separate) - v * (y - common + separate)
    high = a * (x + common + separate) - b * (y + common - separate)
    if recent < 0:
        low, high = -high, -low
    require(low.hi <= high.lo, "endpoint order unresolved")
    return low, high, ceiling_root(norm)


def limits(pair):
    require(pair is not None, "compatibility unverified")
    low, high, amp = pair
    return {
        "outer_mm": [floor(MM * low.lo), ceil(MM * high.hi)],
        "inner_mm": [ceil(MM * low.hi), floor(MM * high.lo)],
        "amplitude_bound_mm": amp,
    }


def equal_case(models):
    cases = {}
    cuts = []
    for name, model in models.items():
        full = limits(support(model, LATE_PAIR, 70, 70))
        full["exact_readings_mm"] = limits(support(model, LATE_PAIR, 70, 70, 0, 0))[
            "outer_mm"
        ]
        cases[name] = full
        for end, p in enumerate(model[1:]):
            u, v = weights(LATE_PAIR, p)
            margin = (
                (u - v) * (70 - COMMON) - 65
                if not end
                else box(73) - (u - v) * (70 + COMMON)
            )
            cuts.append((margin / (u + v), name, end))
    low = min(b.lo for b, _, _ in cuts)
    high = min(b.hi for b, _, _ in cuts)
    require(0 < low < high < SEPARATE, "inspection tolerance")
    winners = [[name, side] for b, name, side in cuts if b.lo <= high]
    # A valid endpoint extremum at E=500 m is necessary to exhibit failure.
    require(
        all(
            cases[name]["inner_mm"][side] < (65 * MM)
            if side == 0
            else cases[name]["inner_mm"][side] > 73 * MM
            for name, side in winners
        ),
        "missed limit",
    )
    return {
        "readings_mm": [70 * MM, 70 * MM],
        "earlier_lead_s": LATE_PAIR,
        "by_label": cases,
        "max_separate_mm": Bound(low, high).bracket(),
        "limiting_ends": winners,
        "opposite_sign_possible": True,
    }


def synthetic(center, lead):
    # A true amplitude below 104.78 km can be completed by two orthogonal
    # radius vectors. The projected velocity at the prediction is zero.
    require(abs(center) < Q("104.78"), "unattainable example")
    interval = trig(lead, Q("14.27") * 3600)[0] * (center * MM)
    a, b = round(interval.lo), round(interval.hi)
    require(a == b, "unresolved rounding")
    return a


def extract_rule(doc, report):
    rule = report["panels"]["restricted"]["3"]["affine"]
    q = rule["earlier_lead_s"]
    require(q == 8460 and not rule["unresolved_leads_s"], "incorrect conditional epoch")
    proposal = doc["profiles"]["restricted3"][(q - 1800) // 60]
    _, budget, _, *_, lval, dval = verify_row(edges(BANDS, q), 3, q, proposal)
    lam = Q(lval, PARAM)
    d = Q(dval, PARAM)
    require(Q(budget, TICKS) >= SEPARATE, "insufficient tolerance")
    radius = 3 - (Q(budget, TICKS) - SEPARATE) / lam
    require(0 < radius < 3, "incorrect restricted error")
    return q, (1 + d) / (2 * lam), (1 - d) / (2 * lam), radius


def examples(doc, report):
    q, u, v, radius = extract_rule(doc, report)
    pairs = []
    for center, left, right in ((-88, -91, -85), (69, 65, 73)):
        recent, early = (synthetic(center, t) for t in (NEAR, q))
        estimated = u * recent - v * early
        fixed = [floor(estimated - MM * radius), ceil(estimated + MM * radius)]
        req = limits(support(BANDS["restricted"], q, Q(recent, MM), Q(early, MM)))
        a, b = req["outer_mm"]
        require(
            left * MM <= fixed[0] <= a <= center * MM <= b <= fixed[1] <= right * MM,
            "wrong band or no admissible example",
        )
        pairs.append(
            {
                "time_zero_mm": center * MM,
                "readings_mm": [recent, early],
                "affine_mm": fixed,
                **req,
            }
        )
    return {"earlier_lead_s": q, "alternatives": pairs}


def build():
    require(
        sha((HERE / "array-plan.md").read_bytes())
        == "e65fd059c96ce1db4e5bffbe30d35322b71a3118e6cf01a0bd2276a2f2a72eed",
        "placement plan",
    )
    models = catalog(inputs())
    proposal = read()
    record, menu = verify(proposal)
    require(
        (HERE / "report.json").read_bytes() == record
        and (HERE / "menu.csv").read_bytes() == menu,
        "different search result",
    )
    return {
        "field": "ABSTAIN",
        "measured_images": 0,
        "evidence": "synthetic examples",
        "array_plan": PLAN,
        "shared_error_mm": 250000,
        "separate_error_mm": 500000,
        "near_lead_s": NEAR,
        "ambiguity_GM1.2": ambiguous(models["GM1.2"]),
        "equal": equal_case(models),
        "restricted": examples(proposal, json.loads(record)),
    }


def local(raw):
    # Fail closed rather than assigning a sign or dropping an unverified branch.
    def deduplicate(pairs):
        require(len(dict(pairs)) == len(pairs), "duplicate key")
        return dict(pairs)

    require(len(raw) <= 2048, "short reduced input required")
    msg = json.loads(raw, object_pairs_hook=deduplicate)
    fields = {"recent_mm", "earlier_mm", "common_mm", "separate_mm"}
    require(
        type(msg) is dict
        and set(msg) == fields | {"frame"}
        and msg["frame"] == "111934_signed_normal_at_900s_and_1800s"
        and all(type(msg[k]) is int and abs(msg[k]) <= 2_000 * MM for k in fields),
        "wrong frame or units",
    )
    values = [
        Q(msg[k], MM) for k in ("recent_mm", "earlier_mm", "common_mm", "separate_mm")
    ]
    cases = {}
    for k, model in catalog(inputs()).items():
        pair = support(model, LATE_PAIR, *values)
        cases[k] = limits(pair) if pair else {"status": "compatibility unresolved"}
    return {
        "field": "ABSTAIN",
        "evidence": "user supplied assumptions, unverified",
        "by_label": cases,
    }


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument(
        "--stdin",
        action="store_true",
        help="private signed component test at two fixed times",
    )
    mode.add_argument(
        "--record", action="store_true", help="write the initial synthetic results once"
    )
    args = cli.parse_args()
    if args.stdin:
        try:
            value = local(sys.stdin.buffer.read(2049))
        except (TypeError, ValueError, RecursionError):
            print(
                "ABSTAIN. Check the frame, signed values, time order, uncertainty and units.",
                file=sys.stderr,
            )
            raise SystemExit(2) from None
        print(json.dumps(value, sort_keys=True, indent=2))
        return
    raw = (json.dumps(build(), sort_keys=True, indent=2) + "\n").encode()
    target = HERE / "signed.json"
    if args.record:
        with target.open("xb") as f:
            f.write(raw)
    require(target.read_bytes() == raw, "different component limits")
    print(
        "Two signed coordinates, 16 expanded alternatives and two restricted examples.",
        sha(raw),
        "ABSTAIN.",
    )


if __name__ == "__main__":
    main()
