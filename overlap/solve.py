"""Compute candidate phase bounds for a continuously moving two-disk passage.

This floating-point producer proposes integers only. check.py establishes the
two adjacent inequalities with independent rational arithmetic.
"""

import argparse
import json
from datetime import datetime
from math import hypot, pi, sin
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PIN = "feb4f28c81978bb564d7bcb613f00252035bee41"
SCALE = 1_000_000
BOUND = 3
ORIENTATIONS = {"edge": (0.0, 0.0), "near": (0.010, 0.001)}


def read(name):
    return json.loads((ROOT / name).read_bytes())


def windows():
    event = datetime.fromisoformat(read("event.json")["ca_utc"])

    def pair(t):
        start, stop = (datetime.fromisoformat(d) for d in t)
        return [round((p - event).total_seconds() * 1000) for p in (start, stop)]

    german = pair(read("forecast.json")["record_utc"])
    east = pair(read("regional/window.json")["recording_utc"])
    return {
        "whole": [-600000, 600000],
        "german": german,
        "both": [german[0], east[1]],
    }


def examples():
    e = read("event.json")
    R = e["primary_km"] / 2
    for row in e["windows"]:
        n, hours = row[:2]
        for idx, branch in ((4, "small"), (8, "large")):
            nominal, spread, diameter = row[idx : idx + 3]
            r = diameter / 2
            low = max(nominal - spread, R + r + 1)
            for label, a in (
                ("min", low),
                ("central", nominal),
                ("max", nominal + spread),
            ):
                yield f"G{n}-{branch}-{label}", R, r, a, hours
            if n == 2 and idx == 4:
                yield "G2-small-72", R, r, 72, hours
    dr = read("dr4-protocol.json")
    for i, label in enumerate(("small", "large")):
        k = dr["ratios"][i]
        s = dr["relative_radii"][i]
        for key, ratio, orbit in (
            ("central", k, s),
            ("stress", k - (0.0493, 0.0445)[i], s - (0.63, 0.80)[i]),
        ):
            J = dr["primary_radius_km"]
            for convention, R in (("primary", J), ("area", J / hypot(1, ratio))):
                for p, hours in enumerate(dr["periods_h"], 1):
                    name = f"D{p}-{label}-{key}-{convention}"
                    yield name, R, R * ratio, R * orbit, hours


def bound(R, r, a, hours, span, angles, rule):
    beta, c = angles
    omega = 2 * pi / (3600 * hours)
    eta = (0.47 + a * omega) / 14.50
    guard = 0 if rule == "nested" else BOUND

    def ok(units):
        angle = omega * (span / 2 + guard) + pi * units / (2 * SCALE)
        z = sin(min(angle, pi / 2))
        sq = a * a * (z * z + c * c * (1 - z * z))
        if rule == "nested":
            return sq <= (R - r) ** 2
        projection = a * ((z + c * beta) * eta + beta * z + c)
        return sq + r * r + 2 * r * projection <= R * R

    if not ok(0):
        return 0
    lo, hi = 0, SCALE
    while hi - lo > 1:
        middle = (lo + hi) // 2
        if ok(middle):
            lo = middle
        else:
            hi = middle
    return lo


def estimate():
    timing = windows()
    models = {}
    for tag, R, r, a, period in examples():
        rho = 3 * pi * a**3 / (6.67430e-11 * (period * 3600) ** 2 * (R**3 + r**3))
        trials = {}
        for key, (t0, t1) in timing.items():
            trials[key] = {}
            for pole, angles in ORIENTATIONS.items():
                trials[key][pole] = {
                    metric: bound(R, r, a, period, (t1 - t0) / 1000, angles, metric)
                    for metric in ("nested", "joined")
                }
        models[tag] = {
            "primary_mm": round(R * SCALE),
            "moon_mm": round(r * SCALE),
            "orbit_mm": round(a * SCALE),
            "period_milliseconds": round(period * 3600000),
            "density_floor_kg_m3": int(rho),
            "coverage_ppm": trials,
        }
    return {
        "plan": PIN,
        "intervals_ms_from_geocentre": timing,
        "closest_passage_pad_s": BOUND,
        "meaning": "lower bounds on the phase fraction without a separate geometric moon interval",
        "control": "ABSTAIN",
        "stations_credited": 0,
        "trials_sampled": 0,
        "models": models,
    }


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--create", action="store_true")
    args = cli.parse_args()
    data = estimate()
    raw = (json.dumps(data, indent=2, sort_keys=True) + "\n").encode()
    dest = HERE / "bounds.json"
    if args.create:
        with dest.open("xb") as out:
            out.write(raw)
    if dest.read_bytes() != raw:
        raise ValueError("published result changed")
    print(
        len(data["models"]), "cases including aliases, two orientations, three windows"
    )
    for label in (
        "G2-small-72",
        "G1-large-min",
        "G2-large-min",
        "D2-large-central-area",
        "D2-large-stress-area",
        "D2-large-stress-primary",
    ):
        item = data["models"][label]
        print(label, item["density_floor_kg_m3"], item["coverage_ppm"])
    print("Proposed numbers. Verify with check.py. ABSTAIN")


if __name__ == "__main__":
    main()
