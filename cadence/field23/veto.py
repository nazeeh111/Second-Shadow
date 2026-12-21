"""Finite certificate for an empty deployment problem on 23 December.

Only projected containment of the entire secondary disk is used. This is
a lower bound on the probability of no distinct geometric secondary dip.
"""

import argparse
import hashlib
import json
from datetime import datetime, timedelta
from fractions import Fraction as F
from math import ceil, comb, floor
from pathlib import Path

from .. import followup, north_frames

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = HERE / "forecast.json"
PINS = {
    "field/primary-plan.md": "e3ad95efc8650eb5618007664d3d7a5a81650b64172cf1b0dad54627e73625d7",
    "protocol.md": "f6961f76b275beedd5f5feb3a3df44201f6d5195733bbc60f7b04540f1d066fa",
    "dr4-protocol.json": "a384697eb15b3a41a39a2d642c4d8b98e1ddb30d9b94ba215a2c4bf53d00c4c4",
    "gaia/scales.json": "ab23f605292298ded65c2e263bcf36a7611fa1163dc0c0f72403ea9f8abe385f",
    "cadence/field23/plan.md": "3bee68cf04e76f439a7351041043c54f114ced06aabc556c3d0ca6dfe66ca85f",
    "cadence/field23/stellar.json": "a6fe130facd353bf4067f411c8730e4cffb1c6488ff05d23e30912373ad517c9",
    "cadence/north.json": "b7f641ad09913a5808ebfbbe9ee2bb36b63ce16ba2713ab1277dc41dc8eaf024",
}
PPB = 10**9
GOAL = F(1, 20)
US = timedelta(microseconds=1)


def need(ok, msg):
    if not ok:
        raise ValueError(msg)


def pin(name):
    raw = (ROOT / name).read_bytes()
    need(
        hashlib.sha256(raw).hexdigest() == PINS[name], "different protocol or evidence"
    )
    return raw


def bounds_pi():
    def atan(k):
        terms = [F((-1) ** n, (2 * n + 1) * k ** (2 * n + 1)) for n in range(18)]
        return sum(terms), sum(terms[:-1])

    a, b = atan(5)
    x, y = atan(239)
    return 16 * a - 4 * y, 16 * b - 4 * x


def arcsine(z):
    need(0 < z < F(1, 2), "outside convergence check")

    def term(n):
        return F(comb(2 * n, n), 4**n * (2 * n + 1)) * z ** (2 * n + 1)

    total = sum(term(n) for n in range(18))
    # The ratio of consecutive positive terms is below z squared.
    return total, total + term(18) / (1 - z * z)


def probability(z, period, seconds):
    a, b = arcsine(z)
    lo, hi = bounds_pi()
    w = F(2 * seconds, 3600 * period)
    edge = lambda value: max(0, value - w)
    out = [floor(PPB * edge(2 * a / hi)), ceil(PPB * edge(2 * b / lo))]
    need(0 <= out[0] <= out[1] <= PPB and out[1] - out[0] <= 1, "phase enclosure")
    return out


def bound(z, t, spans):
    return {k: probability(z, t, width) for k, width in spans.items()}


def tilted(z, period, sine, arc, dt):
    # For |theta| <= arc, sin(theta)^2 + sine^2 cos(theta)^2 <= arc^2+sine^2.
    need(arc > 0 and sine >= 0 and (arc**2 + sine**2) < z**2, "tilt margin")
    value = 2 * arc / bounds_pi()[1] - 2 * dt / (3600 * period)
    need(value > GOAL, "insufficient obstruction")
    return {
        "abs_pole_los_max": str(sine),
        "half_angle_rad": str(arc),
        "uniform_lower_ppb": floor(value * PPB),
        "worst_phase_miss_ppb": PPB,
    }


def main():
    for name in PINS:
        pin(name)
    inputs, gm = followup.references()
    need(
        inputs["star"] == "3379109745411574528"
        and inputs["primary_km"] == "39.4"
        and str(gm["primary_km"]) == "39.4",
        "different object",
    )
    clock = json.loads(north_frames.window())
    start, end = north_frames.ZERO, north_frames.STOP
    width = F((end - start) // US, 1000000)
    lag = F(
        (
            datetime.fromisoformat(inputs["printed"])
            - datetime.fromisoformat(inputs["table"])
        )
        // US,
        1000000,
    )
    need(width == 330 and lag == F("0.8") and clock["event"] == 111927, "time")
    spans = {
        "wide": F(1200),
        "wide_padded": 1200 + lag,
        "recording": width,
        "recording_padded": width + lag,
    }
    primary = F(gm["primary_km"]) / 2
    results = {}
    for w in gm["windows"]:
        for j in (4, 8):
            t, a, d = map(F, (w[1], w[j], w[j + 2]))
            z = (primary - d / 2) / a
            results[f"GM{w[0]}.{j // 4}"] = bound(z, t, spans)
    spec = json.loads(pin("dr4-protocol.json"), parse_float=F)
    scales = json.loads(pin("gaia/scales.json"))["conditional_scales"]
    need(len(scales) == 4, "branch census")
    for s in scales:
        j = int(s["branch"]) - 1
        z = (1 - spec["ratios"][j]) / spec["relative_radii"][j]
        for i, t in enumerate(spec["periods_h"], 1):
            # Relative radii and diameter ratios make the two overall scales cancel.
            results[f"DR4.{j + 1}.{s['radius_convention']}.{i}"] = bound(z, t, spans)
    need(len(results) == 16, "solution count")
    s = gm["windows"][1]
    t, rad, uncertainty, size = map(F, [s[1], s[4], s[5], s[6]])
    gap = primary - size / 2
    minimum = max(primary + size / 2 + 1, rad - uncertainty)
    maximum = rad + uncertainty
    need(
        t == F("14.27") and minimum <= 72 <= maximum and size == F("4.30"),
        "outside family",
    )
    sample = bound(gap / 72, t, spans)
    edge = bound(gap / maximum, t, spans)
    result = {
        "event": 111927,
        "date": "2026-12-23",
        "star_dr3": inputs["star"],
        "contract_revision": "fcfce6b4f6e7e0aad6467f7796be268668467667",
        "inputs": PINS | followup.PINS,
        "recording_utc": clock["utc"],
        "spans_seconds": {k: str(v) for k, v in spans.items()},
        "scope": "Uniform reference phase at a fixed edge-on circular orbit. PPB enclosures refer only to complete containment.",
        "nominal_ppb": results,
        "branch": "GM2.1",
        "diameter_km": "4.30",
        "period_h": "14.27",
        "relative_radius_km": [str(minimum), str(maximum)],
        "witness_72_km_ppb": sample,
        "largest_orbit_ppb": edge,
        "tilt_checks": {
            "witness_wide_padded": tilted(
                gap / 72, t, F(".10"), F(".22"), spans["wide_padded"]
            ),
            "whole_branch_recording_padded": tilted(
                gap / maximum, t, F(".07"), F(".10"), spans["recording_padded"]
            ),
        },
        "miss_upper_requirement_ppb": 50000000,
        "station_minimum": None,
        "reason": "No finite or continuous array qualifies for the stated family.",
        "exclusions": [],
        "confirmed_deployments": 0,
        "field_validation": "PENDING",
        "null_action": "ABSTAIN",
        "ambiguous_or_candidate_action": "REFER FOR INDEPENDENT REDUCTION",
    }
    need(
        sample["wide_padded"][0] > PPB * GOAL
        and edge["recording_padded"][0] > PPB * GOAL,
        "insufficient witness",
    )
    return (json.dumps(result, indent=2, sort_keys=True) + "\n").encode("ascii")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record", action="store_true")
    opt = parser.parse_args()
    body = main()
    if opt.record:
        with OUT.open("xb") as f:
            f.write(body)
    need(body == OUT.read_bytes(), "forecast mismatch")
    print(hashlib.sha256(body).hexdigest(), "ABSTAIN. No admissible deployment.")
