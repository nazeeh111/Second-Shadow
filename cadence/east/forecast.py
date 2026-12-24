"""Pre-event no-layout certificate for GaiaMoons 111934. All inputs are public."""

import argparse
import hashlib
import json
from datetime import datetime, timedelta
from fractions import Fraction as F
from math import factorial, floor, isqrt

from field.catalog import encode, require

from .. import followup
from ..field23 import veto as v
from . import check_clock, clock, stellar
from . import sources as s

OUT = s.HOME / "forecast.json"
PPB = 10**9
PIN = {
    **followup.PINS,
    **{
        k: v.PINS[k]
        for k in (
            "field/primary-plan.md",
            "protocol.md",
            "dr4-protocol.json",
            "gaia/scales.json",
        )
    },
    "cadence/east/plan.md": s.PLAN,
    "cadence/east/chart.json": "bbcdc4dac6bf14a0f412de4913968bd55648933e99366129df1735c414cbad45",
    "cadence/east/files.json": stellar.INVENTORY,
    "cadence/east/clock.json": check_clock.PIN,
    "cadence/east/stellar.json": "ad4e9369b608140c93bd756c7d7413d599871722ee1ce800b66568971a26b786",
    "cadence/east/offsets.json": "372eac58406ee7e898779f99461fff1f725b6b8cf4ab3d6d64a13fa9ed1ca49e",
}


def checked(name):
    path = s.ROOT / name
    data = path.read_bytes()
    require(
        not path.is_symlink() and hashlib.sha256(data).hexdigest() == PIN[name],
        "changed source " + name,
    )
    return data


def critical(gap, axis, period, width):
    """Absolute pole cosine where complete containment alone reaches 5%."""
    phase = F(1, 40) + width / (period * 3600)
    lo, hi = [p * phase for p in v.bounds_pi()]
    require(0 < lo <= hi < 1 and 0 < gap < axis, "critical domain")

    def series(x, n):
        return sum(
            (-1) ** j * x ** (2 * j + 1) / factorial(2 * j + 1) for j in range(n)
        )

    def value(x):
        return ((gap / axis) ** 2 - x * x) / (1 - x * x)

    # Monotone decreasing in sin(angle). An even term count ends negative.
    low, high = value(series(hi, 7)), value(series(lo, 6))
    require(0 < low < high < 1, "no interior solution")
    a = isqrt(floor(low * PPB**2))
    b = isqrt(floor(high * PPB**2)) + 1
    require(b - a == 1, "need tighter cosine bounds")
    return [a, b]


def make():
    for name in PIN:
        checked(name)
    table, gm = s.inputs()
    stellar.prior()
    gate = check_clock.run()
    record = clock.read()
    x, y = (datetime.fromisoformat("2026-12-30T" + t + "Z") for t in record["utc"])
    require(
        y - x == timedelta(seconds=330)
        and x < clock.REF < y
        and record["coordinates"]["epoch_shift_us"] == [-500000, 500000]
        and table["primary_km"] == str(gm["primary_km"]) == "39.4",
        "window or primary",
    )
    durations = {
        "recording": F(330),
        "recording_padded": F(331),
        "wide": F(1200),
        "wide_padded": F(1201),
    }
    r = F(gm["primary_km"]) / 2
    nominal = {}
    for item in gm["windows"]:
        for j in (4, 8):
            period, a, d = map(F, (item[1], item[j], item[j + 2]))
            nominal[f"GM{item[0]}.{j // 4}"] = v.bound(
                (r - d / 2) / a, period, durations
            )
    spec = json.loads(checked("dr4-protocol.json"), parse_float=F)
    for size in json.loads(checked("gaia/scales.json"))["conditional_scales"]:
        z = int(size["branch"]) - 1
        for i, t in enumerate(spec["periods_h"], 1):
            contrast = (1 - spec["ratios"][z]) / spec["relative_radii"][z]
            nominal[f"DR4.{z + 1}.{size['radius_convention']}.{i}"] = v.bound(
                contrast, t, durations
            )
    row = gm["windows"][1]
    period, radius, error, diameter = map(F, (row[1], row[4], row[5], row[6]))
    span = max(r + diameter / 2 + 1, radius - error), radius + error
    require(
        (period, diameter, *span) == tuple(map(F, ("14.27", "4.30", "70.23", "139.33")))
        and len(nominal) == 16,
        "small branch",
    )
    h = r - diameter / 2
    witness = v.bound(h / 72, period, durations)
    whole = v.tilted(
        h / span[1], period, F(".07"), F(".10"), durations["recording_padded"]
    )
    require(
        witness["wide_padded"][0] > PPB // 20
        and whole["uniform_lower_ppb"] > PPB // 20,
        "veto failed",
    )
    return {
        "event": 111934,
        "date": "2026-12-30",
        "star_dr3": s.STAR,
        "contract_revision": s.REV,
        "recording_utc": record["utc"],
        "inputs": PIN,
        "spans_seconds": {k: int(t) for k, t in durations.items()},
        "epoch_limit_us_sensitivity": gate["common_symmetric_epoch_limit_us"],
        "miss_upper_requirement_ppb": PPB // 20,
        "primary_km": "39.4",
        "branch": "GM2.1",
        "diameter_km": "4.30",
        "period_h": "14.27",
        "relative_radius_km": [str(t) for t in span],
        "nominal_ppb": nominal,
        "witness_72_km_ppb": witness,
        "largest_orbit_ppb": v.bound(h / span[1], period, durations),
        "witness_worst_phase_miss_ppb": PPB,
        "whole_branch_recording_padded": whole,
        "sensitivity_only_after_plan": {
            "absolute_pole_cosine_at_5pct_ppb": {
                str(a): critical(h, a, period, durations["recording_padded"])
                for a in (*span, F(72))
            }
        },
        "phase": "Uniform reference phase at a fixed circular orbit, or worst phase separately. Shared across all stations.",
        "scope": "Containment gives a lower bound on misses of distinct geometric secondary dips.",
        "station_minimum": None,
        "reason": "No array meets the full family requirement.",
        "confirmed_deployments": 0,
        "exclusions": [],
        "field_validation": "PENDING",
        "null_action": "ABSTAIN",
        "ambiguous_or_candidate_action": "REFER FOR INDEPENDENT REDUCTION",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record", action="store_true")
    args = parser.parse_args()
    report = make()
    data = encode(report)
    if args.record:
        with OUT.open("xb") as f:
            f.write(data)
    require(data == OUT.read_bytes(), "forecast mismatch")
    print(hashlib.sha256(data).hexdigest(), report["null_action"])
    for key in (
        "witness_72_km_ppb",
        "whole_branch_recording_padded",
        "sensitivity_only_after_plan",
    ):
        print(key, report[key])
