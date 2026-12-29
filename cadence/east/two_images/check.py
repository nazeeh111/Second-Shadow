"""Standalone integer proof for the two-image search. No optimizer or project imports."""

import argparse
import csv
import hashlib
import io
import json
from datetime import UTC, datetime, timedelta
from fractions import Fraction as F
from functools import cache
from math import ceil, factorial, isqrt
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PLAN = "18d86e9f7e201ab8097d88c9bdd22838e87d6922"
FOLLOW = "36727c7d6a1c2745b6de49c70913c65b712b784b"
PINS = {
    "protocol.md": "f6961f76b275beedd5f5feb3a3df44201f6d5195733bbc60f7b04540f1d066fa",
    "certificate.json": "39fab2010d96f5bd91e4783a646adb48a2f89b24543774b28cac8da1d3025b81",
    "event.json": "fd7804339fecfd84d7583732124e0ce65617ef8a86bc834614fc96e5d7ac27a8",
    "dr4-protocol.json": "a384697eb15b3a41a39a2d642c4d8b98e1ddb30d9b94ba215a2c4bf53d00c4c4",
    "gaia/scales.json": "ab23f605292298ded65c2e263bcf36a7611fa1163dc0c0f72403ea9f8abe385f",
    "cadence/targets.json": "6a0e6501ddd0e86906a9cf4f4c826b6ffeb6d3a2c764458e98eb4fd4ac89944b",
    "cadence/east/forecast.json": "96d5f8fe98aae9c1d1d554c8a509a40eb54a7d6ab24dcb2f4fe09265e22d4356",
    "cadence/east/clock.json": "21a46b1853363e74eae83eedfecfbd049f213c2475260f3a71695cb52aa7e739",
    "cadence/east/two_images/plan.md": "c605655e2d38469ce1ee81198cb01eac4c4ba1f56d85569f858a918a5aedcdf2",
    "cadence/east/two_images/followup.md": "667808627376ab044430c79249dad28d12daf9ca75c9caf8574328757ca14945",
}
T0 = datetime(2026, 12, 30, 15, 57, 13, tzinfo=UTC)
NEAR = 900
LEADS = range(1800, 10801, 60)
TICKS = 10**8
PARAM = 10**15
Z = 10**12
N = 10**18
PI = 3141592653589793238
DELTA = 24
DEN = [factorial(k) * N**k for k in range(36)]
BANDS = {"restricted": (126**2, 50400, 54000)}


def require(x, msg):
    if not x:
        raise ValueError(msg)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def inputs():
    results = {}
    for key, h in PINS.items():
        f = ROOT / key
        raw = f.read_bytes()
        require(not f.is_symlink() and sha(raw) == h, "input changed " + key)
        if key.endswith(".json"):
            results[key] = json.loads(raw, parse_float=F)
    return results


def catalog(data):
    """Maximum square radius in km² and both extreme periods in seconds."""
    out = {}
    for i, p, dp, _, a, da, _, _, b, db, _, _ in data["event.json"]["windows"]:
        for j, r in enumerate((a + da, b + db), 1):
            out[f"GM{i}.{j}"] = (r * r, 3600 * (p - dp), 3600 * (p + dp))
    grid = data["dr4-protocol.json"]
    error = data["cadence/targets.json"]["dr4_period_error_h"]
    for k, (ratio, factor) in enumerate(
        zip(grid["ratios"], grid["relative_radii"], strict=True), 1
    ):
        raw = (grid["primary_radius_km"] * factor) ** 2
        for tag, a2 in (
            ("area_equivalent", raw / (1 + ratio * ratio)),
            ("primary", raw),
        ):
            for h, (p, dp) in enumerate(zip(grid["periods_h"], error, strict=True), 1):
                out[f"DR4.{k}.{tag}.{h}"] = (a2, 3600 * (p - F(dp)), 3600 * (p + F(dp)))
    require(
        len(out) == 16
        and out.keys() == data["cadence/east/forecast.json"]["nominal_ppb"].keys(),
        "missing label",
    )
    return dict(sorted(out.items()))


def constants():
    # Machin's identity. Consecutive partial sums enclose each arctangent.
    def arc(q):
        s = sum(F((-1) ** j, (2 * j + 1) * q ** (2 * j + 1)) for j in range(18))
        return s, s + F(1, 37 * q**37)

    a, b = arc(5)
    c, d = arc(239)
    require(PI < N * (16 * a - 4 * d) < N * (16 * b - 4 * c) < PI + 1, "pi")
    require(N * F(22, 7) ** 36 < factorial(36), "Taylor tail")


@cache
def turn(t, period):
    """Cosine and sine scaled by N. Each is within DELTA integer units."""
    require(0 <= 2 * t < period, "angular domain")
    x = (2 * PI * t) // period
    require(type(x) is int, "nonrational time")
    # Angle truncation <2/N. Each coordinate is 1-Lipschitz.
    # Eighteen separately floored terms plus a Taylor tail smaller than 1/N.
    power = 1
    c = s = 0
    for j in range(0, 36, 2):
        c += N * power // DEN[j]
        s += N * power * x // DEN[j + 1]
        power *= -x * x
    return c, s


@cache
def root(x):
    return isqrt((x * N * N) // 1)


def edges(family, q):
    out = []
    for r2, p0, p1 in family.values():
        require(r2 > 0 and 2 * q < p0 <= p1 and 2 * NEAR <= q, "sine ratio domain")
        for p in (p0, p1):
            out.append((r2, root(r2), *turn(NEAR, p), *turn(q, p)))
    return out


def one_image(family):
    # At zero separate error, minimize radius * distance to the rotating
    # unit vector plus |weight|/4. A single endpoint bounds every estimator.
    candidates = []
    rays = edges(family, 1800)
    for r2, r, c, s, _, _ in rays:
        h = root(r2 - F(1, 16))
        require((c - DELTA) * r > N * N // 4 and s > DELTA, "positive single weight")
        lower = (s - DELTA) * h + (c - DELTA) * (N // 4)
        candidates.append((lower, c - s * N // (4 * h)))
    lower, weight = max(candidates)
    upper = max(
        (r + 1) * (isqrt((weight - c) ** 2 + s * s) + 1 + 2 * DELTA) + weight * (N // 4)
        for _, r, c, s, _, _ in rays
    )
    lo = lower * TICKS // (N * N)
    hi = -(-upper * TICKS // (N * N))
    require(hi >= lo > 4 * TICKS and hi - lo <= 2, "single image tolerance")
    return {"minimum_error_ticks": [lo, hi], "weight_e18": weight}


def reserve(family):
    value = max(
        ceil(F(2000 * (PI + 1) * (root(r2) + 1), N * N) / p0)
        for r2, p0, _ in family.values()
    )
    require(
        any(
            F(2000 * PI * root(r2), N * N) / p0 > value - 1
            for r2, p0, _ in family.values()
        ),
        "one-second motion rounding",
    )
    return value


def range_at(rows, width, lam, d, uncertainty=0):
    """Enclose signed noise headroom in integer units of 1/(4 N^3) km.

    For the stored proposal lam,d are exact multiples of 1/N. Fixed
    comparator weights can differ by 'uncertainty' ticks in each axis.
    """
    require(
        0 <= d <= N and 0 < lam <= 2 * N and 0 <= uncertainty < N,
        "normalized coordinates",
    )
    lin = (4 * width * lam - d) * N * N
    drift = (4 * width + 1) * uncertainty * N * N
    # At the rounded point a sum of absolute sine/cosine errors bounds
    # the norm error. Varying lam and d adds at most 3 uncertainty / N.
    slack = (4 * DELTA + 6 * uncertainty) * N
    high = low = 0
    for _, r, c1, s1, c2, s2 in rows:
        x = 2 * N * lam - (N + d) * c1 + (N - d) * c2
        y = (N - d) * s2 - (N + d) * s1
        n = isqrt(x * x + y * y)
        low = max(low, 2 * r * (n - slack))
        high = max(high, 2 * (r + 1) * (n + 1 + slack))
    return lin - drift - high, lin + drift - low


def headroom(rows, width, lam, d, uncertainty=0):
    lo, hi = range_at(rows, width, lam, d, uncertainty)
    scale = 4 * N**3
    return lo * TICKS // scale, -(-hi * TICKS // scale)


def baseline(q, kind):
    if kind == "velocity":
        x = (q - NEAR) * N // (q + NEAR)
        return x, x, 1
    # Fixed circular continuation at 14.5 h. Round the exact sine ratios out.
    require(kind == "fixed", "comparator")
    s = turn(NEAR, 52200)[1]
    t = turn(q, 52200)[1]
    v = turn(q - NEAR, 52200)[1]

    def ratio(num):
        a = num - 2 * DELTA
        b = s + t - 2 * DELTA
        require(a > 0 and b > 0, "fixed-period signs")
        lo = N * a // (b + 4 * DELTA)
        hi = -(-N * (a + 4 * DELTA) // b)
        return lo, hi - lo

    l1, e1 = ratio(v)
    l2, e2 = ratio(t - s)
    return l1, l2, max(e1, e2)


def outer(row, width, cut, threshold):
    """Necessary upper half-plane for achieving threshold, scaled by 4 N Z."""
    r2, _, c1, s1, c2, s2 = row
    _, x, y = cut
    require(x * x + y * y <= r2 * Z * Z, "dual direction outside disk")
    # Since d >= 0, round up both the constant and d coefficient separately.
    outward = 4 * DELTA * (abs(x) + abs(y))
    a = 4 * N * (width * Z - x)
    b = 2 * ((c1 + c2) * x + (s1 + s2) * y) - N * Z + outward
    c = 2 * ((c1 - c2) * x + (s1 - s2) * y) + outward - threshold * (4 * N * Z // TICKS)
    return a, b, c


def empty(planes):
    """Eliminate lambda then d in integer half-planes A lambda+B d+C >= 0."""
    positive = [(1, 0, 0)]
    negative = [(-1, 0, 2)]
    remaining = [(1, 0), (-1, 1)]
    for a, b, c in planes:
        if a == 0:
            remaining.append((b, c))
        elif a > 0:
            positive.append((a, b, c))
        else:
            negative.append((a, b, c))
    for a, b, c in positive:
        for u, v, w in negative:
            remaining.append((a * v - u * b, a * w - u * c))
    if any(b == 0 and c < 0 for b, c in remaining):
        return True
    return any(
        b * w - v * c < 0 for b, c in remaining if b > 0 for v, w in remaining if v < 0
    )


def verify_row(rows, width, lead, record):
    require(type(record) is list and len(record) == 5, "record")
    q, lo, lval, dval, cuts = record
    require(
        all(type(i) is int for i in (q, lo, lval, dval)) and q == lead, "wrong lead"
    )
    require(type(cuts) is list and 1 <= len(cuts) <= 3, "number of supporting planes")
    require(0 < dval < PARAM and 0 < lval < 2 * PARAM, "weights")
    planes = []
    for cut in cuts:
        require(
            type(cut) is list
            and len(cut) == 3
            and all(type(x) is int for x in cut)
            and 0 <= cut[0] < len(rows),
            "cut syntax",
        )
        planes.append(outer(rows[cut[0]], width, cut, lo + 2))
    require(empty(planes), f"upper bound not proved at {q}")
    a, b = headroom(rows, width, lval * (N // PARAM), dval * (N // PARAM))
    require(a >= lo and b <= lo + 2, f"coefficient value not enclosed at {q}")
    ref = []
    for method in ("velocity", "fixed"):
        left, right = headroom(rows, width, *baseline(q, method))
        require(0 <= right - left <= 2 and left <= lo + 2, "inconsistent benchmark")
        ref.extend((left, right))
    return [q, lo, lo + 2, *ref, lval, dval]


def utc(q):
    return (T0 - timedelta(seconds=q)).isoformat().replace("+00:00", "Z")


def decision(table, offset, jitter):
    win = max(table, key=lambda r: r[offset])
    lo = win[offset]
    hi = max(row[offset + 1] for row in table)
    require(hi < 0 or lo >= 0, "decision within enclosure")
    possible = [r[0] for r in table if r[offset + 1] >= lo]
    second = max(r[offset + 1] for r in table if r[0] != win[0])
    result = {
        "headroom_ticks": [lo, hi],
        "next_upper_ticks": second,
        "unresolved_leads_s": possible if len(possible) > 1 else [],
    }
    if hi < 0:
        result["status"] = "fails even at zero separate error"
        return result
    result.update(
        status="conditional",
        earlier_lead_s=win[0],
        earlier_utc=utc(win[0]),
        per_image_mm=lo // 100,
        remaining_after_1s_mm=lo // 100 - 1000 * jitter,
    )
    if offset == 1:
        result.update(lambda_e15=win[-2], d_e15=win[-1])
    return result


def verify(proposal):
    constants()
    data = inputs()
    families = {"restricted": BANDS, "expanded": catalog(data)}
    require(
        set(proposal)
        == {"coordinate_scale", "normal_scale", "budget_scale", "profiles", "plan"}
        and proposal["plan"] == PLAN
        and all(
            type(proposal[k]) is int and proposal[k] == expected
            for k, expected in (
                ("coordinate_scale", PARAM),
                ("normal_scale", Z),
                ("budget_scale", TICKS),
            )
        ),
        "scales or plan",
    )
    require(
        set(proposal["profiles"]) == {s + str(w) for s in families for w in (3, 4)},
        "panels",
    )
    details = io.StringIO()
    writer = csv.writer(details, lineterminator="\n")
    writer.writerow(
        [
            "panel",
            "width_km",
            "earlier_lead_s",
            "affine_lo",
            "affine_hi",
            "velocity_lo",
            "velocity_hi",
            "fixed_lo",
            "fixed_hi",
            "lambda_e15",
            "d_e15",
        ]
    )
    results = {}
    for panel, models in families.items():
        # Both families contain radius 104.78 km at 14.27 h. This one member
        # excludes the other coefficient signs, the origin and lambda >= 2
        # for either positive target. See the proof in README.md.
        test = F("14.27") * 3600
        r = F("104.78")
        if panel == "expanded":
            r2, pmin, pmax = models["GM2.1"]
            require(r2 >= r * r and pmin <= test <= pmax, "common witness")
        require(
            r * (turn(NEAR, test)[1] - DELTA) > 4 * N
            and r * (turn(5850, test)[0] - DELTA) > 4 * N
            and max(LEADS) * 4 < test,
            "sign test",
        )
        jitter = reserve(models)
        group = {
            "names": list(models),
            "single_image": one_image(models),
            "one_second_reserve_m": jitter,
        }
        for width in (3, 4):
            profile = panel + str(width)
            table = []
            for q, record in zip(LEADS, proposal["profiles"][profile], strict=True):
                values = verify_row(edges(models, q), width, q, record)
                table.append(values)
                writer.writerow([panel, width, *values])
            group[str(width)] = {
                key: decision(table, index, jitter)
                for key, index in (("affine", 1), ("velocity", 3), ("fixed", 5))
            }
        results[panel] = group
    out = {
        "plan": PLAN,
        "event": 111934,
        "evidence": "synthetic_design",
        "site_status": "no sites assigned",
        "field": "ABSTAIN",
        "measured_images": 0,
        "excluded": [],
        "near_utc": utc(NEAR),
        "earlier_menu_s": [1800, 10800, 60],
        "rules_tested": 604,
        "ticks_per_km": TICKS,
        "common_mm": 250000,
        "panels": results,
    }
    return (
        (json.dumps(out, sort_keys=True, indent=2) + "\n").encode(),
        details.getvalue().encode(),
    )


def read():
    raw = (HERE / "planes.json").read_bytes()
    data = json.loads(raw)
    require(
        (json.dumps(data, sort_keys=True, separators=(",", ":")) + "\n").encode()
        == raw,
        "proposal bytes",
    )
    return data


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        "--record", action="store_true", help="write the first checked records only"
    )
    args = cli.parse_args()
    records = verify(read())
    files = (HERE / "report.json", HERE / "menu.csv")
    if args.record:
        require(not any(p.exists() for p in files), "existing report")
        for p, raw in zip(files, records, strict=True):
            with p.open("xb") as f:
                f.write(raw)
    for p, raw in zip(files, records, strict=True):
        require(p.read_bytes() == raw, "changed " + p.name)
        print(p.name, sha(raw))
    print("604 affine intervals and 1208 matched comparisons. No observation. ABSTAIN.")


if __name__ == "__main__":
    main()
