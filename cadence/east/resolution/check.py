"""Replay measurement windows with projected distances, no project imports."""

import hashlib
import json
from datetime import UTC, datetime, timedelta
from fractions import Fraction as Q
from functools import cache
from math import ceil, factorial, isqrt
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
KEY = "247b50d68a03694729c55a771578194389b67f5f"
PINS = {
    "event.json": "fd7804339fecfd84d7583732124e0ce65617ef8a86bc834614fc96e5d7ac27a8",
    "dr4-protocol.json": "a384697eb15b3a41a39a2d642c4d8b98e1ddb30d9b94ba215a2c4bf53d00c4c4",
    "gaia/scales.json": "ab23f605292298ded65c2e263bcf36a7611fa1163dc0c0f72403ea9f8abe385f",
    "cadence/targets.json": "6a0e6501ddd0e86906a9cf4f4c826b6ffeb6d3a2c764458e98eb4fd4ac89944b",
    "cadence/east/resolution/plan.md": "bc5867ef6689bcba6215b45464f1c2e4b89bf42f56f9c965d54f6d434f6c06c2",
    "cadence/east/forecast.json": "96d5f8fe98aae9c1d1d554c8a509a40eb54a7d6ab24dcb2f4fe09265e22d4356",
    "cadence/east/clock.json": "21a46b1853363e74eae83eedfecfbd049f213c2475260f3a71695cb52aa7e739",
    "cadence/east/earth/solve.py": "e00f164b0b90cb4f28afa4ddda393ea729966e1667b75ddd8a952c903449aa39",
    "epochs/geometry.py": "1c16bff38f58ebbf51a36ab274834a60d062dec3b7cd0fc5a31e7d0e9ac8d888",
    "cadence/east/earth/plan.md": "abba35ad0ad7193246aae2f2a7a78c239715659c2d3bf38982cdd85c10d4f582",
}
WHEN = datetime(2026, 12, 30, 15, 57, 13, tzinfo=UTC)
LO, HI = 900, 36 * 3600
PI0, PI1 = Q("3.141592653589793238"), Q("3.141592653589793239")
N = 10**21
DEN = [factorial(k) * N**k for k in range(32)]


def check(value, why):
    if not value:
        raise ValueError(why)


def sources():
    doc = {}
    for path, h in PINS.items():
        f = ROOT / path
        b = f.read_bytes()
        check(not f.is_symlink() and hashlib.sha256(b).hexdigest() == h, path)
        if f.suffix == ".json":
            doc[path] = json.loads(b, parse_float=Q)

    def partial(d, n):
        return sum(Q((-1) ** i, (2 * i + 1) * d ** (2 * i + 1)) for i in range(n))

    check(
        16 * partial(5, 16) - 4 * partial(239, 17) > PI0
        and 16 * partial(5, 17) - 4 * partial(239, 16) < PI1,
        "Machin bounds",
    )
    t = doc["cadence/targets.json"]
    check(
        t["gm30"]["reference"] == iso(0)
        and Q(t["gm30"]["velocity_kms"]) == Q("-14.95")
        and t["half_window_s"] == 600,
        "epoch",
    )
    heights = doc["cadence/east/clock.json"]["coordinates"]["height_m"]
    check(
        heights == [-100, 4000]
        and Q("6382.137") * Q("360.98564736629") * PI1 / (180 * 86400) < Q("0.47"),
        "observer speed",
    )
    return doc


def models(d, wide):
    # Each tuple holds the squared orbit radius, squared sum of disk
    # radii, shortest period and longest period. No rounded catalogue km.
    e = d["event.json"]
    result = {}
    for item in e["windows"]:
        ident, p, u, _, a, da, m, _, b, db, n, _ = item
        dp = u if wide else 0
        for k, (radius, spread, moon) in enumerate(((a, da, m), (b, db, n)), start=1):
            outer = radius + (spread if wide else 0)
            h = (e["primary_km"] + moon) / 2
            result[f"GM{ident}.{k}"] = (
                outer**2,
                h**2,
                3600 * (p - dp),
                3600 * (p + dp),
            )
    g = d["dr4-protocol.json"]
    sigma = d["cadence/targets.json"]["dr4_period_error_h"]
    for i, (ratio, radial) in enumerate(
        zip(g["ratios"], g["relative_radii"], strict=True), 1
    ):
        for conv, divisor in (("primary", 1), ("area_equivalent", 1 + ratio**2)):
            r2 = g["primary_radius_km"] ** 2 / divisor
            for k, p in enumerate(g["periods_h"], 1):
                dp = Q(sigma[k - 1]) if wide else 0
                result[f"DR4.{i}.{conv}.{k}"] = (
                    radial**2 * r2,
                    (1 + ratio) ** 2 * r2,
                    3600 * (p - dp),
                    3600 * (p + dp),
                )
    check(
        len(result) == 16
        and set(result) == d["cadence/east/forecast.json"]["nominal_ppb"].keys(),
        "family",
    )
    for a2, h2, p, q in result.values():
        check(
            a2 > h2 > 0
            and 0 < p <= q
            and a2 * (2 * PI1 / p) ** 2 < (16 - Q("14.95") - Q(".47")) ** 2,
            "16 km/s bound",
        )
    return result


def sqrt_pair(x):
    y = isqrt(x * N * N // 1)
    return y, y + int(y * y != x * N * N)


def series(z, odd):
    # Floor each signed term independently. k=14 truncates above,
    # k=15 below, for 0<=z/N<=pi/2. Results are scaled by N.
    term = z if odd else 1
    low = high = 0
    for i in range(16):
        quot = (term * N) // DEN[2 * i + odd]
        low += quot
        if i < 15:
            high += quot + 1
        term *= -z * z
    return low, high


@cache
def trig(turns):
    # This checker works only with offsets strictly inside a half-turn cell.
    low = (turns * PI0 * N) // 1
    high = ceil(turns * PI1 * N)
    check(0 <= low <= high and 2 * high < PI0 * N, "endpoint rounding")
    return (
        series(high, 0)[0],
        series(low, 0)[1],
        series(low, 1)[0],
        series(high, 1)[1],
    )


@cache
def supports(A2, H2, D, pad, angle):
    # A worst-case angular displacement can always be realized edge-on.
    # The threshold is positive, so clamping a negative projection at
    # zero cannot affect this decision.
    check(0 <= angle and D * D <= A2, "bad distance")
    if angle >= Q(1, 2):
        return False
    c0, c1, s0, s1 = trig(angle)
    z0, z1 = sqrt_pair(A2 - D * D)
    h0, h1 = sqrt_pair(H2)
    lower = D * c0 * N - z1 * s1 - (h1 + pad * N) * N
    upper = D * c1 * N - z0 * s0 - (h0 + pad * N) * N
    check(lower > 0 or upper <= 0, "indeterminate tangency")
    return lower > 0


def span(case, D, pad, n, low=LO, high=HI):
    a2, h2, p, q = case

    def displacement(x):
        return max(n - 2 * (x - 601) / q, 2 * (x + 601) / p - n)

    def safe(x):
        return supports(a2, h2, D, pad, displacement(x))

    # The larger of two opposite affine slopes is minimized at the
    # crossing or a boundary. Find one discrete minimizer and expand.
    crossing = (n * p * q - 601 * (q - p)) / (p + q)
    a = max(low, min(high, crossing // 1))
    center = min((a, min(a + 1, high)), key=displacement)
    if not safe(center):
        return None
    l, r = low - 1, center
    while r - l > 1:
        m = (l + r) // 2
        if safe(m):
            r = m
        else:
            l = m
    first = r
    l, r = center, high + 1
    while r - l > 1:
        m = (l + r) // 2
        if safe(m):
            l = m
        else:
            r = m
    return first, l


def intervals(case, D, pad):
    if case[0] < D * D:
        return None
    check(2 * (HI + 601) / case[2] < 12, "half-turn limit")
    return [v for n in range(13) if (v := span(case, D, pad, n)) is not None]


def union(cases):
    # Sweep start/stop events to obtain times for which all compatible
    # labels are active. Empty input has its own state.
    if not cases:
        return None
    events = {}
    for windows in cases:
        for a, z in windows:
            events[a] = events.get(a, 0) + 1
            events[z + 1] = events.get(z + 1, 0) - 1
    count = 0
    start = None
    rows = []
    for x, v in sorted(events.items()):
        if not v:
            continue
        if count == len(cases):
            check(start is not None, "range never opened")
            rows.append((start, x - 1))
            start = None
        count += v
        if count == len(cases):
            start = x
    check(count == 0, "unfinished range")
    return rows


def iso(t):
    return (WHEN - timedelta(seconds=t)).isoformat().replace("+00:00", "Z")


def translate(windows):
    return None if windows is None else [[x, z, iso(z), iso(x)] for x, z in windows]


def expected():
    doc = sources()
    runs = {}
    count = 0
    for tag in ("central", "expanded"):
        catalog = models(doc, tag == "expanded")
        branch = runs[tag] = {}
        groups = {
            "GM2.1 only": ["GM2.1"],
            "small GaiaMoons": [f"GM{i}.1" for i in range(1, 5)],
            "DR4": sorted(k for k in catalog if "area" in k or "primary" in k),
            "all": sorted(catalog),
        }
        for d in (30, 50, 70, 75, 90, 120, 200, 300, 500, 1000):
            outcome = branch[str(d)] = {}
            for gap in (0, 1600):
                sets = {k: intervals(c, d, Q(gap, 1000)) for k, c in catalog.items()}
                count += len(sets)
                output = {}
                for group, keys in groups.items():
                    keep = [k for k in keys if sets[k] is not None]
                    allin = union([sets[k] for k in keep])
                    output[group] = {
                        "compatible": keep,
                        "all_retained": keep == keys,
                        "windows": translate(allin),
                    }
                outcome[str(gap)] = {
                    "labels": {k: translate(v) for k, v in sets.items()},
                    "groups": output,
                }
    check(count == 640, "incomplete")
    return {
        "event": 111934,
        "time": iso(0),
        "plan_revision": KEY,
        "sources": PINS,
        "lead_s": [900, 129600],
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


def verify(record):
    body = (
        json.dumps(expected(), sort_keys=True, separators=(",", ":")) + "\n"
    ).encode()
    check(record == body, "measurement case or window mismatch")


if __name__ == "__main__":
    verify((HERE / "times.json").read_bytes())
    print(
        "640 label and 160 group decisions, all integer leads. No measurement. ABSTAIN."
    )
