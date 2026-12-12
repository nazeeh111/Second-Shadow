"""Independent rational replay. It uses direct endpoint inequalities and a sky dot product."""

import json
from fractions import Fraction as Q
from functools import lru_cache
from hashlib import sha256
from pathlib import Path

BASE = Path(__file__).resolve().parent
SCALE = 10**12
LOCK = {
    "event.json": "fd7804339fecfd84d7583732124e0ce65617ef8a86bc834614fc96e5d7ac27a8",
    "dr4-protocol.json": "a384697eb15b3a41a39a2d642c4d8b98e1ddb30d9b94ba215a2c4bf53d00c4c4",
    "epochs/chart.json": "e9abfa38fff6a9a456c9f69d5d87c476212ba8438a0efca04c45369ca7084531",
}


def require(ok, why):
    if not ok:
        raise ValueError(why)


def inp(name):
    b = (BASE.parent / name).read_bytes()
    require(sha256(b).hexdigest() == LOCK[name], "unrecognized inputs")
    return json.loads(b, parse_float=Q)


def pi_bounds():
    def atan(n):
        seq = [Q((-1) ** k, (2 * k + 1) * n ** (2 * k + 1)) for k in range(19)]
        return sum(seq[:-1]), sum(seq)

    l, u = atan(5)
    a, b = atan(239)
    low, high = 16 * l - 4 * b, 16 * u - 4 * a
    # Reduce large denominators on purpose, rounding outward.
    m = 10**22
    return Q(low * m // 1, m), Q(-(-high * m // 1), m)


PI = pi_bounds()


@lru_cache(None)
def forward(x, is_sine):
    """Enclose sin or cos at the specified rational multiple of pi, for x <= 1/3."""
    require(0 <= x <= Q(1, 3), "angle outside monotonic domain")
    out = []
    for pi in PI if is_sine else reversed(PI):
        t = x * pi
        term = t if is_sine else Q(1)
        total = term
        for i in range(1, 14):
            deg = 2 * i + int(is_sine)
            term *= -t * t / ((deg - 1) * deg)
            total += term
        # 13 is odd, so the partial sum is a lower bound.
        out.append(total if not out else total - term)
    return out


def scaled(pair):
    require(
        len(pair) == 2
        and all(type(n) is int for n in pair)
        and 0 <= pair[0] <= pair[1] <= pair[0] + 1,
        "bracket width",
    )
    return tuple(Q(n, SCALE) for n in pair)


def sky(a, b, interval):
    # Direct rectangular direction-vector dot product.
    def angles(text):
        d = list(map(Q, text.split()))

        def base60(seq):
            return (seq[0] * 3600 + seq[1] * 60 + seq[2]) / 3600

        return base60(d[:3]) / 12, base60(d[3:]) / 180

    ra, de = angles(a)
    rb, df = angles(b)
    one, two = forward(de, True), forward(df, True)
    u, v, w = forward(de, False), forward(df, False), forward(abs(ra - rb), False)
    lo, hi = scaled(interval)
    values = [one[i] * two[i] + u[i] * v[i] * w[i] for i in range(2)]
    require(
        forward(lo / 180, False)[0]
        >= values[1]
        >= values[0]
        >= forward(hi / 180, False)[1],
        "sight lines",
    )
    return lo / 180, hi / 180


def width(nominal, separation, ratio, p, half):
    # L=max(0,2*asin(ratio)/pi - 4H/P - separation). Invert via monotone sine.
    lo, hi = scaled(nominal)
    s, t = separation
    require(0 <= s <= t and 0 <= lo <= hi < 1, "width domain")
    if lo:
        require(
            forward((lo + t) / 2 + 2 * half / p, True)[1] <= ratio,
            "overstated lower bound",
        )
    require(
        forward((hi + s) / 2 + 2 * half / p, True)[0] >= ratio,
        "understated upper bound",
    )


def verify(doc):
    j = inp("event.json")
    k = inp("epochs/chart.json")
    m = inp("dr4-protocol.json")
    require(
        j["ca_utc"] == "2026-12-21T00:38:16.2+00:00"
        and k["span"] == ["2026-12-30T20:30:00Z", "2026-12-30T20:45:00Z"],
        "unexpected epochs",
    )
    gap = 9 * 86400 + 20 * 3600 + 37 * 60 + 30 - (38 * 60 + Q("16.2"))
    half = Q(k["half_window_s"])
    require(
        half == 600
        and doc["elapsed_tenths_s"] == gap * 10
        and doc["denominator"] == SCALE
        and doc["second_midpoint_convention"] == "2026-12-30T20:37:30+00:00"
        and doc["decision"] == "ABSTAIN"
        and doc["field_verified"] is False
        and doc["angle_unit"] == "half turn"
        and doc["scope"] == "full containment only",
        "scope or timing",
    )
    lo, hi = sky(j["icrf"], k["astrometric"], doc["sightline_separation_deg"])
    inputs = {}
    for i in [0, 1]:
        for v in ("area_equivalent", "primary"):
            for alias in [0, 1]:
                # Primary scale cancels in the radius ratio.
                inputs[f"DR4.{i + 1}.{v}.{alias + 1}"] = (
                    (1 - m["ratios"][i]) / m["relative_radii"][i],
                    3600 * m["periods_h"][alias],
                )
    for w in j["windows"]:
        for index, axis in [(1, 4), (2, 8)]:
            inputs[f"GM{w[0]}.{index}"] = (
                (j["primary_km"] - w[axis + 2]) / (2 * w[axis]),
                3600 * w[1],
            )
    for d in ("72.0", "70.23"):
        inputs["GM2.1.at_" + d] = (Q("17.55") / Q(d), 3600 * Q("14.27"))
    require(set(inputs) == set(doc["records"]) and len(inputs) == 18, "case set")
    for name, (ratio, p) in inputs.items():
        item = doc["records"][name]
        n = item["nearest_half_turns"]
        require(type(n) is int and 0 < ratio < Q(1, 4), "branch")
        d = abs(2 * gap - n * p) / p
        l, r = scaled(item["advance_mod_pi"])
        require(l <= d <= r and hi <= d and d + hi < Q(1, 2), "winding")
        width(item["one_window"], (0, 0), ratio, p, half)
        joint = item["joint_maximum_full_containment"]
        width(joint, (d - hi, d - lo), ratio, p, half)
        width(item["reverse_coplanar"], (d + lo, d + hi), ratio, p, half)
        require(
            item["veto_by_containment"] is (joint[0] > SCALE // 20)
            and item["worst_phase_miss_is_one_witnessed"] is (joint[0] > 0),
            "false decision",
        )

    box = doc["sensitivity_DR4_1_long"]
    p = 3600 * Q("14.291")
    q = 3600 * Q("14.295")
    # Bound both positive and negative residuals independently at adverse endpoints.
    lower = 2 * (gap - 180) / q - 33 - Q(5, 360)
    upper = 2 * (gap + 180) / p - 33 - Q(2, 180)
    require(
        box["residual_span"] == [lower * SCALE // 1, -(-upper * SCALE // 1)], "offset"
    )
    a, b = [Q(x, SCALE) for x in box["common_inner_interval"]]
    ratio = Q("0.8519") / Q("4.32")
    for angle in (a, b, a + lower, b + upper):
        require(
            forward(abs(angle) + 1200 / p, True)[1] <= ratio,
            "not contained for the whole interval",
        )
    cheap = 2 * ratio * 7 / 22 - 2400 / p - max(0, upper) + min(0, lower)
    require(
        cheap > Q(1, 20) and b - a > cheap and box["floor"] == (b - a) * SCALE,
        "box lower bound",
    )
    return cheap


if __name__ == "__main__":
    result = verify(json.loads((BASE / "joint.json").read_bytes()))
    print(
        f"PASS 18 endpoint proofs. Even sin(x) <= x proves at least {int(result * 100000) / 1000:.3f}% in the sensitivity box. ABSTAIN."
    )
