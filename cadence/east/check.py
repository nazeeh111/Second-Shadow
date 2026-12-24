"""Independent sine bounds for the East Asia forecast. Standalone."""

import hashlib
import json
from datetime import datetime, timedelta
from fractions import Fraction as R
from math import factorial
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
ID = "96d5f8fe98aae9c1d1d554c8a509a40eb54a7d6ab24dcb2f4fe09265e22d4356"
BILLION = 10**9


def check(c, why):
    if not c:
        raise ValueError(why)


def pi():
    # atan(1/2) + atan(1/3) is pi/4 by the tangent addition formula.
    def atan(n):
        terms = [R((-1) ** i, (2 * i + 1) * n ** (2 * i + 1)) for i in range(38)]
        return sum(terms), sum(terms[:-1])

    a, b = atan(2)
    c, d = atan(3)
    check(
        4 * (a + c) > R("3.141592653589793238")
        and 4 * (b + d) < R("3.141592653589793239"),
        "pi",
    )


def sine(x, n):
    check(0 < x < 1, "monotone range")
    return sum((-1) ** j * x ** (2 * j + 1) / factorial(2 * j + 1) for j in range(n))


def endpoint(report, ratio, seconds, period):
    a, b = report
    check(
        type(a) is type(b) is int and 0 <= a <= b <= BILLION and b - a <= 1, "rounding"
    )
    extra = seconds / (period * 3600)
    # Test the claimed thresholds directly, without evaluating arcsine.
    if a:
        x = R("3.141592653589793239") * (extra + R(a, 2 * BILLION))
        check(sine(x, 11) <= ratio, "overstated lower bound")
    x = R("3.141592653589793238") * (extra + R(b, 2 * BILLION))
    check(sine(x, 10) >= ratio, "understated upper endpoint")


def tilt(body, gap, axis, seconds, period, u, theta):
    limit = R("3.141592653589793239")
    check(
        R(body["abs_pole_los_max"]) == u and R(body["half_angle_rad"]) == theta,
        "different angles",
    )
    # Projected radius squared divided by a squared is at most u^2+theta^2.
    check(axis**2 * (theta**2 + u**2) < gap**2, "containment failed")
    p = body["uniform_lower_ppb"]
    check(
        BILLION // 20
        < p
        <= BILLION * (2 * theta / limit - 2 * seconds / (3600 * period))
        and body["worst_phase_miss_ppb"] == BILLION,
        "probability",
    )


def verify_record(doc):
    check(
        doc["branch"] == "GM2.1"
        and doc["diameter_km"] == "4.30"
        and doc["period_h"] == "14.27",
        "stress model",
    )
    check(
        doc["null_action"] == "ABSTAIN"
        and doc["exclusions"] == []
        and doc["witness_worst_phase_miss_ppb"] == BILLION
        and doc["station_minimum"] is None
        and doc["ambiguous_or_candidate_action"] == "REFER FOR INDEPENDENT REDUCTION",
        "overclaim",
    )
    check(
        doc["contract_revision"] == "5b0d929b1297ef5ef10dd794b7628fb4704fce4d"
        and doc["inputs"]["cadence/east/plan.md"]
        == "c0a65d288f2937d62624ce0a8b797b01c72c6b51f3c5614a5e7d29a17d318c7d"
        and len(doc["inputs"]) == 14,
        "registration",
    )
    report = json.loads((HERE / "stellar.json").read_bytes())
    check(
        report["event"] == doc["event"] == 111934
        and report["dr3_id"] == doc["star_dr3"]
        and report["blend_cleared"] is False
        and report["path_update"] is False
        and report["exclusion"] is False,
        "data scope",
    )


def threshold(bounds, gap, axis, period):
    # At the cutoff the limiting projected separation is the difference
    # in radii. Check both sides at exactly 5% after trimming the full span.
    lo, hi = bounds
    check(
        type(lo) is int and type(hi) is int and 0 < lo < hi < BILLION and hi - lo == 1,
        "cosine precision",
    )
    cycles = R(1, 40) + R(331, 3600 * period)
    left = sine(R("3.141592653589793238") * cycles, 10)
    right = sine(R("3.141592653589793239") * cycles, 11)

    def length_sq(pt, y):
        s = R(pt, BILLION)
        return axis**2 * (s * s + (1 - s * s) * y * y)

    check(length_sq(lo, right) < gap**2 < length_sq(hi, left), "threshold straddle")


def validate():
    data = (HERE / "forecast.json").read_bytes()
    check(hashlib.sha256(data).hexdigest() == ID, "forecast pin")
    f = json.loads(data)
    verify_record(f)
    for name, digest in f["inputs"].items():
        check(hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest, "input")
    check(
        f["null_action"] == "ABSTAIN"
        and not f["exclusions"]
        and f["field_validation"] == "PENDING"
        and f["station_minimum"] is None
        and f["confirmed_deployments"] == 0
        and f["miss_upper_requirement_ppb"] == 50000000,
        "interpretation",
    )
    pi()

    def read(name):
        return json.loads((ROOT / name).read_bytes(), parse_float=R)

    origin = read("event.json")
    table = read("cadence/targets.json")["gm30"]
    chart = read("cadence/chart.json")["gm30"]
    check(
        table["star"] == f["star_dr3"] == "3376075917951396096"
        and origin["dr3"] != table["star"]
        and f["event"] == 111934
        and table["url"].endswith("p=111934"),
        "target",
    )
    clock = read("cadence/east/clock.json")
    x, y = [datetime.fromisoformat("2026-12-30T" + s + "Z") for s in f["recording_utc"]]
    gap = datetime.fromisoformat(chart["printed"]) - datetime.fromisoformat(
        table["reference"]
    )
    check(
        clock["utc"] == f["recording_utc"]
        and y - x == timedelta(seconds=330)
        and gap == timedelta(0)
        and clock["coordinates"]["epoch_shift_us"] == [-500000, 500000]
        and f["date"] == "2026-12-30"
        and f["epoch_limit_us_sensitivity"] == [1171364, 1171365],
        "window",
    )
    spans = {
        "wide": R(1200),
        "wide_padded": R(1201),
        "recording": R(330),
        "recording_padded": R(331),
    }
    check({k: R(v) for k, v in f["spans_seconds"].items()} == spans, "coverage span")

    def row(values, ratio, period):
        check(values.keys() == spans.keys(), "missing case")
        for k, s in spans.items():
            endpoint(values[k], ratio, s, period)

    primary = R(table["primary_km"]) / 2
    check(primary == R("19.7"), "disk scale")
    results = f["nominal_ppb"]
    seen = set()
    for w in origin["windows"]:
        for j in (1, 2):
            k = f"GM{w[0]}.{j}"
            seen.add(k)
            row(results[k], (primary - w[4 * j + 2] / 2) / w[4 * j], w[1])
    more = read("dr4-protocol.json")
    for j in (1, 2):
        for scale in ("area_equivalent", "primary"):
            for i, p in enumerate(more["periods_h"], 1):
                k = f"DR4.{j}.{scale}.{i}"
                seen.add(k)
                row(
                    results[k],
                    (1 - more["ratios"][j - 1]) / more["relative_radii"][j - 1],
                    p,
                )
    check(seen == set(results) and len(seen) == 16, "missing model")
    chosen = origin["windows"][1]
    h = primary - chosen[6] / 2
    per = chosen[1]
    low, high = map(R, f["relative_radius_km"])
    check(
        h == R("17.55")
        and per == R("14.27")
        and low == chosen[4] - chosen[5]
        and high == chosen[4] + chosen[5]
        and primary + chosen[6] / 2 + 1 < low <= 72 <= high == R("139.33"),
        "witness support",
    )
    row(f["witness_72_km_ppb"], h / 72, per)
    row(f["largest_orbit_ppb"], h / high, per)
    tilt(
        f["whole_branch_recording_padded"],
        h,
        high,
        spans["recording_padded"],
        per,
        R(".07"),
        R(".10"),
    )
    check(sample_min(f) > BILLION // 20, "72 km obstruction")
    critical = f["sensitivity_only_after_plan"]["absolute_pole_cosine_at_5pct_ppb"]
    check(set(critical) == {str(low), str(high), "72"}, "missing boundary")
    for radius, interval in critical.items():
        threshold(interval, h, R(radius), per)
    return f


def sample_min(f):
    return min(row[0] for row in f["witness_72_km_ppb"].values())


if __name__ == "__main__":
    doc = validate()
    print(
        "16 model labels and 2 stress radii, four spans, three pole thresholds verified. No qualifying layout. ABSTAIN."
    )
