"""Two fixed viewing directions and one unknown orbital phase. Arithmetic in half turns."""

import argparse
import datetime as dt
import json
from fractions import Fraction as F
from math import comb, factorial, isqrt
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
S = 10**12
LOW = F("3.14159265358979323846")
HIGH = F("3.14159265358979323847")


def ensure(valid, msg):
    if not valid:
        raise ValueError(msg)


def bracket(lo, hi):
    ensure(lo <= hi, "empty interval")
    return [lo * S // 1, -((-hi * S) // 1)]


def angle(text):
    a, b, c, d, e, f = map(F, text.split())
    ensure(
        0 < d < 24 and 0 <= min(b, c, e, f) and max(b, c, e, f) < 60,
        "expected two northern stars",
    )
    return (3600 * a + 60 * b + c) / 240, d + e / 60 + f / 3600


def sin_cos(x, odd, upper):
    # Last term has the sign of the desired one-sided approximation.
    ensure(0 <= x <= F(1, 2), "small angles only")
    return sum(
        (-1) ** k * x ** (2 * k + odd) / factorial(2 * k + odd)
        for k in range(9 if upper else 10)
    )


def arcsin(x):
    ensure(0 <= x <= F(1, 4), "arcsine domain")
    approx = sum(
        F(comb(2 * j, j), 4**j * (2 * j + 1)) * x ** (2 * j + 1) for j in range(16)
    )
    return approx, approx + x**33 / (1 - x * x)


def separation(first, second):
    a, b = angle(first)
    c, d = angle(second)
    ensure(abs(a - c) < 5, "unexpected hour angle")

    def hav(pi, other, upper):
        return (
            sin_cos(abs(b - d) * pi / 360, 1, upper) ** 2
            + sin_cos(b * other / 180, 0, upper)
            * sin_cos(d * other / 180, 0, upper)
            * sin_cos(abs(a - c) * pi / 360, 1, upper) ** 2
        )

    small = hav(LOW, HIGH, False)
    big = hav(HIGH, LOW, True)
    scale = 10**18
    u = F(isqrt(small * scale**2 // 1), scale)
    v = F(isqrt(big * scale**2 // 1) + 1, scale)
    return 2 * arcsin(u)[0] / HIGH, 2 * arcsin(v)[1] / LOW


def pair(k, period, gap, half, theta):
    """When d>=theta, the triangle bound is tight. Reject other branches here."""
    n = 2 * gap / period
    winding = (n + F(1, 2)) // 1
    residual = abs(n - winding)
    ensure(0 <= theta[0] <= theta[1] <= residual <= F(1, 2), "unsupported geometry")
    lo, hi = arcsin(k)
    h = 2 * half / period
    left = max(F(0), 2 * (lo / HIGH - h))
    right = max(F(0), 2 * (hi / LOW - h))
    ensure(right < F(1, 2) and 2 * hi / LOW + theta[1] < F(1, 2), "wrapped overlap")
    l = max(F(0), left - residual + theta[0])
    u = max(F(0), right - residual + theta[1])
    opposite = (
        min(residual + theta[0], 1 - residual - theta[0]),
        min(residual + theta[1], 1 - residual - theta[1]),
    )
    ensure(
        opposite[0] <= opposite[1] and residual + theta[1] < F(1, 2),
        "opposite orientation wrap",
    )
    return {
        "nearest_half_turns": winding,
        "advance_mod_pi": bracket(residual, residual),
        "one_window": bracket(left, right),
        "joint_maximum_full_containment": bracket(l, u),
        "reverse_coplanar": bracket(
            max(F(0), left - opposite[1]), max(F(0), right - opposite[0])
        ),
        "veto_by_containment": l > F(1, 20),
        "worst_phase_miss_is_one_witnessed": l > 0,
    }


def guard(k, window, gap, box):
    angle_lo, angle_hi = (F(v) / 180 for v in box["sightline_deg"])
    p, q = (F(v) * 3600 for v in box["period_h"])
    slip = F(box["phase_slip_s"])
    ensure(
        p <= q and p > 0 and 0 <= angle_lo <= angle_hi and 0 <= slip < gap,
        "invalid box",
    )
    offset_min = 2 * (gap - slip) / q - 33 - angle_hi
    offset_max = 2 * (gap + slip) / p - 33 - angle_lo
    half = arcsin(k)[0] / HIGH - 2 * window / p
    # Keep the same subset of initial phases over all allowed offsets.
    lo = -half - min(0, offset_min)
    hi = half - max(0, offset_max)
    start = bracket(lo, lo)[1]
    end = bracket(hi, hi)[0]
    return {
        "residual_span": bracket(offset_min, offset_max),
        "common_inner_interval": [start, end],
        "floor": max(0, end - start),
    }


def result():
    def read(path):
        return json.loads(path.read_bytes(), parse_float=F)

    one = read(ROOT / "event.json")
    two = read(HERE / "chart.json")
    dr4 = read(ROOT / "dr4-protocol.json")
    times = list(map(dt.datetime.fromisoformat, two["span"]))
    midpoint = times[0] + (times[1] - times[0]) / 2
    elapsed = midpoint - dt.datetime.fromisoformat(one["ca_utc"])
    gap = F(elapsed // dt.timedelta(microseconds=1), 10**6)
    window = F(two["half_window_s"])
    ensure(0 < (times[1] - times[0]).total_seconds() <= 2 * window, "uncovered chart")
    sep = separation(one["icrf"], two["astrometric"])
    records = {}
    for idx, (k, s) in enumerate(
        zip(dr4["ratios"], dr4["relative_radii"], strict=True), 1
    ):
        for j, p in enumerate(dr4["periods_h"], 1):
            for conv in ("primary", "area_equivalent"):
                records[f"DR4.{idx}.{conv}.{j}"] = pair(
                    (1 - k) / s, 3600 * p, gap, window, sep
                )
    R = one["primary_km"] / 2
    for row in one["windows"]:
        for n in (1, 2):
            a = row[4 * n]
            radius = row[4 * n + 2] / 2
            records[f"GM{row[0]}.{n}"] = pair(
                (R - radius) / a, row[1] * 3600, gap, window, sep
            )
    row = one["windows"][1]
    for a in (72, row[4] - row[5]):
        records["GM2.1.at_" + str(float(a))] = pair(
            (R - row[6] / 2) / a, row[1] * 3600, gap, window, sep
        )
    stress = guard(
        (1 - dr4["ratios"][0]) / dr4["relative_radii"][0],
        window,
        gap,
        two["sensitivity"],
    )
    ensure(stress["floor"] > S // 20, "sensitivity threshold not established")
    return {
        "denominator": S,
        "angle_unit": "half turn",
        "scope": "full containment only",
        "decision": "ABSTAIN",
        "field_verified": False,
        "second_midpoint_convention": midpoint.isoformat(),
        "elapsed_tenths_s": int(gap * 10),
        "sightline_separation_deg": bracket(180 * sep[0], 180 * sep[1]),
        "records": records,
        "sensitivity_DR4_1_long": stress,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    doc = result()
    bits = json.dumps(doc, sort_keys=True, indent=2, allow_nan=False) + "\n"
    if args.check:
        ensure((HERE / "joint.json").read_text() == bits, "stale joint result")
        print(
            "PASS 18 joint calculations, same phase across both dates. Field ABSTAIN."
        )
    else:
        print(bits, end="")


if __name__ == "__main__":
    main()
