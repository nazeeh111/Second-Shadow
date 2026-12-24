"""Standalone certificate reader. No imports from this or another project.

Check the sky dot product, endpoint inequalities, signed zeros by inversion,
and one coplanar orbit propagated to both reported instants for every result.
"""

import json
from datetime import datetime, timedelta
from fractions import Fraction as F
from functools import lru_cache
from hashlib import sha256
from math import isqrt
from pathlib import Path

BASE = Path(__file__).resolve().parents[2]
S = 10**12
U = 10**6
FIXED = {
    "cadence/east/chart.json": "bbcdc4dac6bf14a0f412de4913968bd55648933e99366129df1735c414cbad45",
    "cadence/east/forecast.json": "96d5f8fe98aae9c1d1d554c8a509a40eb54a7d6ab24dcb2f4fe09265e22d4356",
    "cadence/east/plan.md": "c0a65d288f2937d62624ce0a8b797b01c72c6b51f3c5614a5e7d29a17d318c7d",
    "cadence/targets.json": "6a0e6501ddd0e86906a9cf4f4c826b6ffeb6d3a2c764458e98eb4fd4ac89944b",
    "dr4-protocol.json": "a384697eb15b3a41a39a2d642c4d8b98e1ddb30d9b94ba215a2c4bf53d00c4c4",
    "epochs/chart.json": "e9abfa38fff6a9a456c9f69d5d87c476212ba8438a0efca04c45369ca7084531",
    "event.json": "fd7804339fecfd84d7583732124e0ce65617ef8a86bc834614fc96e5d7ac27a8",
    "gaia/scales.json": "ab23f605292298ded65c2e263bcf36a7611fa1163dc0c0f72403ea9f8abe385f",
}
G = 4 * 3600 + 40 * 60 + 17
BANDS = ("nominal", "expanded")
TESTS = ("protrude", "disjoint")
WIDTHS = (0, 600, 780)


def must(valid, tag):
    if not valid:
        raise ValueError("two-star check: " + tag)


def same(a, b, tag):
    must(json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True), tag)


def fields(obj, names):
    must(type(obj) is dict and set(obj) == set(names), "field list")


def short(z, scale=U, width=2):
    must(
        type(z) is list
        and len(z) == 2
        and all(type(q) is int for q in z)
        and 0 <= z[1] - z[0] <= width,
        "signed limits",
    )
    return F(z[0], scale), F(z[1], scale)


def pi():
    # Machin formula with the next omitted arctan term.
    def partial(n):
        terms = [F((-1) ** j, (2 * j + 1) * n ** (2 * j + 1)) for j in range(23)]
        return sum(terms[:-1]), sum(terms)

    a, b = partial(5)
    c, d = partial(239)
    t = 10**24
    return F((16 * a - 4 * d) * t // 1, t), F(-((4 * c - 16 * b) * t // 1), t)


PI = pi()


@lru_cache(None)
def trig(x, sine=True):
    must(0 <= x <= F(1, 3), "sine domain")
    bounds = []
    for factor in PI if sine else PI[::-1]:
        z = factor * x
        term = z if sine else F(1)
        v = term
        for j in range(1, 16):
            k = 2 * j + int(sine)
            term *= -z * z / ((k - 1) * k)
            v += term
        bounds.append(v if not bounds else v - term)
    return tuple(bounds)


def direction(text):
    h, m, s, d, b, c = map(F, text.split())
    return ((h * 60 + m) * 60 + s) / 43200, ((d * 60 + b) * 60 + c) / 648000


def sky(doc):
    for file, expected in FIXED.items():
        must(sha256((BASE / file).read_bytes()).hexdigest() == expected, file)
    same(doc["source"], FIXED, "input inventory")
    first = json.loads((BASE / "cadence/targets.json").read_bytes())["gm30"]
    second = json.loads((BASE / "epochs/chart.json").read_bytes())
    same(doc["stars"], [first["star"], second["star"]], "two distinct stars")
    t0 = datetime.fromisoformat(first["reference"])
    a, b = map(datetime.fromisoformat, second["span"])
    t1 = a + (b - a) / 2
    same(
        doc["reference_utc"],
        [q.strftime("%Y-%m-%dT%H:%M:%SZ") for q in (t0, t1)],
        "time convention",
    )
    same(doc["gap_s"], G, "gap")
    must(t1 - t0 == timedelta(seconds=G) and b - a == timedelta(seconds=900), "chart")
    ra, dec = direction(first["astrometric"])
    rb, df = direction(second["astrometric"])
    # Dot product in the coordinates of the first meridian.
    u, v = trig(dec), trig(df)
    x, y, z = trig(dec, False), trig(df, False), trig(abs(ra - rb), False)
    dot = [u[i] * v[i] + x[i] * y[i] * z[i] for i in (0, 1)]
    low, high = short(doc["ray_angle_trillionths_deg"], 180 * S, 1)
    must(
        0 < low < high < F(1, 100)
        and trig(low, False)[0] >= dot[1] >= dot[0] >= trig(high, False)[1],
        "sight-line separation",
    )
    return low, high


def alternatives():
    # Independent integer transcription. Axes and radii for GaiaMoons in 10 m.
    for i in range(1, 5):
        period, err, choices = (
            (52344000, 8244000, ((5682, 240), (5165, 1900)))
            if i % 2
            else (51372000, 576000, ((7023, 215), (6435, 1905)))
        )
        for j, (a, r) in enumerate(choices, 1):
            yield (
                f"GM{i}.{j}",
                (period, err, (F(a, 100), F(a, 100)), (F(1970 - r, a), F(1970 + r, a))),
            )
    for i, (ratio, orbit) in enumerate(((1481, 43200), (9173, 52300)), 1):
        thresholds = (F(10000 - ratio, orbit), F(10000 + ratio, orbit))
        for label in ("primary", "area_equivalent"):
            r2 = F(19715 * orbit, 10**7) ** 2
            if label == "area_equivalent":
                r2 /= 1 + F(ratio, 10000) ** 2
            small = isqrt((r2 * S * S) // 1)
            large = small + int(F(small, S) ** 2 < r2)
            axes = (F(small, S), F(large, S))
            for j, (period, err) in enumerate(
                ((25516800, 108000), (51454800, 1411200)), 1
            ):
                yield f"DR4.{i}.{label}.{j}", (period, err, axes, thresholds)


def interval(p, h, angle):
    # Check a lower bound for any orbit and any independent time offsets.
    u = 2 * G / p
    must(F(1, 2) < u < F(3, 2), "nearest integer")
    gap = abs(u - 1)
    must(gap > angle[1], "residual branch")
    x = (gap - 4 * h / p - angle[1]) / 2
    y = (gap - 4 * h / p - angle[0]) / 2
    return trig(max(0, x))[0], trig(max(0, y))[1]


def orbit(row, periods, h, angle, axes, k, sign):
    """Check one absolute phase and time propagation, without inverse trig."""
    fields(row, ("at_s", "margin_mm", "phase_trillionths", "period_ms"))
    a, b = row["at_s"]
    same(row["at_s"], [h * sign, -h * sign], "edge directions")
    p = F(row["period_ms"], 1000)
    must(p in periods and type(row["period_ms"]) is int, "unallowed period")
    phi = short(row["phase_trillionths"], S, 1)
    # Work in the plane, with ray 1 at zero and ray 2 at positive angle.
    # The signed phase at the first epoch must split the excess arc.
    w = sign * (2 * G / p - 1)
    must(phi[0] <= (angle[0] - w) / 2 <= (angle[1] - w) / 2 <= phi[1], "witness phase")
    # Propagate the same phase along the same orbit. Subtract the signed
    # integer half turn from the second direction before evaluating sine.
    x1 = [phase + 2 * sign * a / p for phase in phi]
    x2 = [
        phase + 2 * sign * (G + b) / p - sign - ray
        for phase, ray in zip(phi, angle[::-1], strict=True)
    ]
    must(x1[1] < 0 < x2[0], "witness ordering")
    upper = max(trig(-x1[0])[1], trig(x2[1])[1]) - k
    lower = min(interval(t, h, angle)[0] for t in periods) - k
    low, high = short(row["margin_mm"])
    must(
        low <= min(r * lower for r in axes) <= max(r * upper for r in axes) <= high,
        "unsound clearance or unattained witness",
    )
    must(high < 0 or low > 0, "margin unresolved")
    return low > 0


def inspect(trial, kind, spec, band, angle):
    p, e, axes, ratio = spec
    fields(
        trial,
        (
            *TESTS,
            "axis_trillionths_km",
            "coplanar_witness_sense",
            "period_ms",
            "poles_included",
        ),
    )
    must(trial["poles_included"] == "all", "pole scope")
    ms = [p] if band == "nominal" else [p - e, p + e]
    same(trial["period_ms"], ms, "period endpoints")
    pp = [F(t, 1000) for t in ms]
    sign = 1 if 2 * G > pp[0] else -1
    same(trial["coplanar_witness_sense"], sign, "witness motion")
    must(all(1 > sign * (2 * G / t - 1) > angle[1] for t in pp), "common affine branch")
    must(short(trial["axis_trillionths_km"], S, 1) == axes, "axis")
    k = ratio[TESTS.index(kind)]
    result = trial[kind]
    fields(result, ("radius_fraction", "last_integer_s", "windows", "zero_us"))
    must(result["radius_fraction"] == str(k), "wrong contact condition")
    a, b = short(result["zero_us"])
    # The signed threshold is the root of the continued central-angle
    # expression, even for negative times where no window qualifies.
    must(
        a // 1 == b // 1
        and min(interval(t, a, angle)[0] for t in pp) > k
        and min(interval(t, b, angle)[1] for t in pp) < k,
        "strict zero",
    )
    last = a // 1 if a > 0 else None
    same(result["last_integer_s"], last, "integer limit")
    windows = result["windows"]
    widths = set(WIDTHS)
    if last is not None:
        widths.update((last, last + 1))
    fields(windows, map(str, widths))
    for h in widths:
        good = orbit(windows[str(h)], pp, h, angle, axes, k, sign)
        must(good == (last is not None and h <= last), "sign")
    return len(widths)


def summary(rows, kind, given):
    cuts = [r[kind]["last_integer_s"] for r in rows.values()]
    opts = {"last_integer_s": None if None in cuts else min(cuts), "windows": {}}
    for h in map(str, WIDTHS):
        values = {name: r[kind]["windows"][h]["margin_mm"] for name, r in rows.items()}
        upper = min(b for a, b in values.values())
        names = sorted(name for name, (a, b) in values.items() if a <= upper)
        # Any tied reported extrema here come from exactly duplicated rows.
        specs = dict(alternatives())
        must(
            all(specs[n] == specs[names[0]] for n in names),
            "distinct possible limiters",
        )
        opts["windows"][h] = {
            "limiting_models": names,
            "nonpositive_models": sorted(n for n, (a, b) in values.items() if b < 0),
            "margin_mm": [min(a for a, b in values.values()), upper],
        }
    same(given, opts, "family result")


def verify(doc):
    sensitivity = "post_plan_GM1.1_GM3.1_protrusion_period_floor_us"
    fields(
        doc,
        (
            "scope",
            "units",
            "source",
            "stars",
            "reference_utc",
            "gap_s",
            "ray_angle_trillionths_deg",
            "groups",
            sensitivity,
            "decision",
            "exclusions",
            "field_validation",
        ),
    )
    must(
        doc["decision"] == "ABSTAIN"
        and doc["field_validation"] == "PENDING"
        and doc["exclusions"] == []
        and doc["scope"]
        == "Minimum over fixed models of the better of the two whole-window clearances."
        and doc["units"]
        == "Signed mm and microsecond enclosures describe arithmetic only.",
        "scope",
    )
    angle = sky(doc)
    spec = dict(alternatives())
    fields(doc["groups"], BANDS)
    n = 0
    for band, packet in doc["groups"].items():
        fields(packet, ("models", "full_family"))
        rows = packet["models"]
        fields(rows, spec)
        fields(packet["full_family"], TESTS)
        for kind in TESTS:
            for name, trial in rows.items():
                n += inspect(trial, kind, spec[name], band, angle)
            summary(rows, kind, packet["full_family"][kind])
    fields(doc[sensitivity], ("600", "780"))
    for key, limits in doc[sensitivity].items():
        a, b = short(limits)
        h = int(key)
        k = spec["GM1.1"][-1][0]
        must(
            44100 < a < b < 52344
            and interval(a, h, angle)[1] < k < interval(b, h, angle)[0],
            "sensitivity",
        )
    return n


def unique(pairs):
    result = dict(pairs)
    must(len(result) == len(pairs), "duplicate key")
    return result


if __name__ == "__main__":
    path = Path(__file__).with_name("two.json")
    count = verify(json.loads(path.read_bytes(), object_pairs_hook=unique))
    print(
        "16 labels per period model, 64 contact limits,",
        count,
        "signed margins and common-orbit witnesses. ABSTAIN",
    )
