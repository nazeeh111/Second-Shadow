"""Read both frozen Gaia satellite tables in local-only mode and test every branch."""

import argparse
import hashlib
import itertools
import json
import math
import sys
from collections import Counter
from fractions import Fraction as F
from functools import cache
from pathlib import Path
from xml.etree import ElementTree

HERE = Path(__file__).resolve().parent
SRC = HERE.parents[1]
sys.path.insert(0, str(HERE))
import horizons as h

PROTOCOL = "1b7094d9bc3bd8c07f126fab09b8acb93ced3094"
WINDOW = 240
GAMMA = F(1, 5)
FIVE = F(1, 20)
DEG = 10**9
D = 10**46
# Machin enclosure of pi at fixed-point precision, checked in check.py.
PI_LO = 31415926535897932384626433832795028841971693993
TABLES = {
    "PhysModel": (
        "afcaeb5f7b399f2a1c5793a629591c91a840d9046659bfceaa6262c88465d824",
        719,
        22,
    ),
    "Detections": (
        "b6072d584fe97692af0126187f2a02f098095b3d96beb72be6461553ded63078",
        1200,
        16,
    ),
}
need = h.need


def encode(item):
    return (json.dumps(item, sort_keys=True, indent=2, allow_nan=False) + "\n").encode(
        "ascii"
    )


def inputs(base):
    import duckdb

    actual = {}
    index = json.loads((SRC / "gaia" / "scales.json").read_bytes())["sources"]
    for kind, (sha, n, p) in TABLES.items():
        target = Path(base) / ("AstrometricSatellite" + kind + ".parquet")
        raw = target.read_bytes()
        need(
            h.sha(raw) == sha == index[kind]["sha256"]
            and hashlib.md5(raw).hexdigest() == index[kind]["md5"],
            "changed catalogue",
        )
        source = duckdb.read_parquet(str(target))
        need(source.shape == (n, p), "changed rows")
        ((xml,),) = duckdb.execute(
            "select value from parquet_kv_metadata(?) where key='IVOA.VOTable-Parquet.content'",
            [str(target)],
        ).fetchall()
        units = {
            x.attrib["name"]: x.get("unit")
            for x in ElementTree.fromstring(xml).findall(".//{*}FIELD")
        }
        need(list(units) == source.columns, "metadata drift")
        if kind == "Detections":
            need(units["wobble_period"] == "h" and units["radius"] == "km", "units")
        else:
            need(units["pole_long"] == units["pole_lat"] == "deg", "pole units")
        by = {}
        keys = set()
        for data in source.fetchall():
            row = dict(zip(source.columns, data, strict=True))
            pair = (row["number_mp"], row["source_id"])
            identity = pair + (
                row["transit_id" if kind == "Detections" else "model_number"],
            )
            need(
                pair[0] and pair[1] and identity not in keys,
                "repeated row or empty identifier",
            )
            keys.add(identity)
            by.setdefault(pair, []).append(row)
        actual[kind] = by
    pairs = set(actual["PhysModel"])
    need(
        len(pairs) == len({n for n, _ in pairs}) == len({v for _, v in pairs}) == 718
        and pairs == set(actual["Detections"]),
        "incorrect join",
    )
    return actual


def ceil(n, d):
    return -(-n // d)


def sine(x):
    """Enclose sin(degrees) for nonnegative rational nanodegree ticks.

    The odd Taylor partial sum ending at k=21 lies below sin. That
    ending at k=22 lies above. Directed integer rounding at every step.
    """
    need(type(x) is int and 0 <= x <= 90 * DEG, "sine interval")
    lo = x * PI_LO // (180 * DEG)
    hi = ceil(x * (PI_LO + 1), 180 * DEG)
    low_term, high_term = lo, hi
    left, right = lo, hi
    for k in range(1, 23):
        denominator = D * D * 2 * k * (2 * k + 1)
        low_term = low_term * lo * lo // denominator
        high_term = ceil(high_term * hi * hi, denominator)
        if k % 2:
            left -= high_term
            right -= low_term
        else:
            if k != 22:
                left += low_term
            right += high_term
    return F(left, D), F(right, D)


@cache
def angle(ratio):
    need(0 <= ratio <= 1, "invalid ratio")
    if not ratio:
        return F(0), F(0)
    if ratio == 1:
        return F(90), F(90)
    guess = round(math.degrees(math.asin(float(ratio))) * DEG)
    # The hardware approximation only proposes a bracket.
    a, b = max(0, guess - 1), min(90 * DEG, guess + 1)
    need(sine(a)[1] <= ratio <= sine(b)[0], "inconclusive sine bound")
    return F(a, DEG), F(b, DEG)


def display(interval, scale=10**8):
    a, b = interval
    need(a <= b, "bad interval")
    return [math.floor(a * scale), math.ceil(b * scale)]


def shape(s, k):
    need(0 < k <= 1 and s > 1 + k, "model is not a detached positive pair")
    return angle((1 - k) / s), angle((1 + k) / s)


def lower(s, k, period, horizon=WINDOW, drift=GAMMA):
    need(period > 0 and horizon >= 0 and 0 <= drift < 90, "duration")
    window_angle = 360 * F(horizon, period)
    inside, _ = shape(s, k)
    return tuple(max(F(0), (v - drift - window_angle) / 90) for v in inside)


def classification(bounds):
    if bounds[0] > FIVE:
        return "obstruction"
    if bounds[1] <= FIVE:
        return "undecided"
    return "threshold"


def match(item):
    return all(type(x) in (int, float) and math.isfinite(x) for x in item)


def all_pairs(data):
    physical = data["PhysModel"]
    signals = data["Detections"]
    objects = Counter()
    rows = Counter()
    totals = Counter()
    for pair in sorted(physical):
        answers = []
        for rec in physical[pair]:
            for i in ("1", "2"):
                values = (rec["rel_separation" + i], rec["k" + i])
                reasons = []
                if not match(values):
                    reasons.append("unpaired")
                elif not (0 < values[1] <= 1 and values[0] > 1 + values[1]):
                    reasons.append("invalid")
                rows[reasons[0] if reasons else "tested"] += 1
                for detection in signals[pair]:
                    period = detection["wobble_period"]
                    if reasons:
                        verdict = reasons[0]
                    elif not match([period]) or period <= 0:
                        verdict = "invalid"
                    else:
                        s, k = map(F, values)
                        verdict = classification(lower(s, k, F(period) * 3600))
                    totals[verdict] += 1
                    answers.append(verdict)
        if "obstruction" in answers:
            objects["obstruction"] += 1
        elif "undecided" in answers:
            objects["tested_without_obstruction"] += 1
        else:
            objects["no_resolved_test"] += 1
    need(sum(objects.values()) == 718 and sum(rows.values()) == 2 * 719, "coverage")
    return {
        "physical_branch_slots": dict(rows),
        "signal_by_slot": dict(totals),
        "objects": dict(objects),
    }


def target(data):
    pair = (449, -4284962806)
    (signal,) = data["Detections"][pair]
    (model,) = data["PhysModel"][pair]
    need(
        model["model_number"] == 1
        and model["pole_long"] == 67
        and model["pole_lat"] == 13,
        "target",
    )
    return {
        "signal": {
            k: signal[k]
            for k in (
                "radius",
                "radius_error",
                "wobble_period",
                "wobble_period_error",
                "confidence_interval_period",
            )
        },
        "physical": {
            k: model[k]
            for k in (
                "pole_long",
                "pole_lat",
                "k1",
                "k2",
                "k1error",
                "k2error",
                "rel_separation1",
                "rel_separation2",
                "rel_separation1_error",
                "rel_separation2_error",
            )
        },
        "asteroid": 449,
        "source_id": str(pair[1]),
    }


def period_intervals(signal):
    p = F(signal["wobble_period"]) * 3600
    results = {}
    for name, field in (
        ("nominal", None),
        ("one", "wobble_period_error"),
        ("wide", "confidence_interval_period"),
    ):
        u = F(signal[field]) * 3600 if field else 0
        need(0 <= u < p, "positive period range")
        results[name] = (p - u, p + u)
    return results


def closest(gap, periods, half=WINDOW):
    """Minimum undirected orbital angle anywhere on the two windows."""
    shortest, longest = periods
    need(0 < shortest <= longest and gap >= 0 and half >= 0, "date band")
    a = 360 * F(max(0, gap - 2 * half), longest)
    b = 360 * F(gap + 2 * half, shortest)
    n = math.ceil(a / 180)
    if n * 180 <= b:
        return F(0), {"type": "alias", "half_turn": n}
    options = [
        (a - 180 * (n - 1), {"type": "short_gap_long_period", "half_turn": n - 1}),
        (180 * n - b, {"type": "long_gap_short_period", "half_turn": n}),
    ]
    return min(options, key=lambda x: x[0])


def cases(values):
    model = values["physical"]
    radius = F(values["signal"]["radius"])
    info = {}
    for i in ("1", "2"):
        k = F(model["k" + i])
        s = F(model["rel_separation" + i])
        dk = F(model["k" + i + "error"])
        ds = F(model["rel_separation" + i + "_error"])
        rp = float(radius) / math.sqrt(1 + float(k) ** 2)
        need(
            dk >= 0 and ds >= 0 and k - dk > 0 and k + dk <= 1 and s - ds > 1 + k + dk,
            "shape ranges",
        )
        info[i] = (
            s,
            k,
            s - ds,
            k + dk,
            {
                "primary_radius_km": round(rp, 5),
                "satellite_diameter_km": round(2 * rp * float(k), 5),
                "orbital_scale_km": round(rp * float(s), 5),
            },
        )
    return info


def target_result(raw):
    need(h.sha((HERE / "plan.md").read_bytes()) == h.PLAN, "frozen protocol")
    pairs = cases(raw)
    periods = period_intervals(raw["signal"])
    singles = {}
    for i, (s, k, sm, km, scale) in pairs.items():
        half, wide = shape(s, k)
        envelope = shape(sm, km)[1]
        checks = {}
        for drift in (F(0), GAMMA):
            lo, hi = lower(s, k, periods["nominal"][0], drift=drift)
            checks[str(drift)] = {
                "lower_bound_percent": display((100 * lo, 100 * hi)),
                "class": classification((lo, hi)),
                "aligned_phase_certain": lo > 0,
            }
        singles[i] = {
            "scale": scale,
            "nesting_angle": display(half),
            "contact_angle": display(wide),
            "box_contact_angle": display(envelope),
            "nominal": checks,
        }
    details = {}
    for a, b in itertools.combinations(h.EPOCHS, 2):
        delta = int((h.EPOCHS[b] - h.EPOCHS[a]).total_seconds())
        rec = {"gap_seconds": delta}
        for name, band in periods.items():
            tight, at = closest(delta, band)
            view = {}
            for mode in ("mean", "box"):
                worst = []
                for s, k, sm, km, _ in pairs.values():
                    _, (low, high) = shape(s, k) if mode == "mean" else shape(sm, km)
                    worst.append((tight - 2 * high, tight - 2 * low))
                threshold = min(p for p, _ in worst), min(q for _, q in worst)
                view[mode] = {
                    "critical_angle": display(threshold),
                    "sufficient_caps": [n for n in (5, 30) if n < threshold[0]],
                }
            rec[name] = {"separation_deg": str(tight), "attained": at, **view}
        details[a + b] = rec
    order = sorted(details, key=lambda k: -F(details[k]["wide"]["separation_deg"]))
    maxima = details[order[0]]["wide"]["separation_deg"]
    return {
        "model": "orthographic circular disk geometry",
        "station_deployment": "ABSTAIN",
        "protocol": PROTOCOL,
        "forecast_times": {
            k: t.strftime("%Y-%m-%dT%H:%MZ") for k, t in h.EPOCHS.items()
        },
        "half_window_s": WINDOW,
        "fractions": "exact degree quotients",
        "interval_denominator": 10**8,
        "units": "degrees except percentages and lengths as labelled",
        "hypotheses": raw,
        "single": singles,
        "pair": details,
        "priority": order,
        "top_pairs": [
            k for k in order if details[k]["wide"]["separation_deg"] == maxima
        ],
        "brightest": "AE",
        "measurements": 0,
        "sky_track": None,
    }


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--gaia", type=Path)
    cli.add_argument("--first", action="store_true")
    opts = cli.parse_args()
    path = HERE / "screen.json"
    if opts.gaia:
        data = inputs(opts.gaia)
        raw = target(data)
        report = target_result(raw)
        report["transfer"] = all_pairs(data)
    else:
        need(not opts.first, "use the verified catalogues for registration")
        old = json.loads(path.read_bytes())
        report = target_result(old["hypotheses"])
        report["transfer"] = old["transfer"]
    if opts.first:
        with path.open("xb") as file:
            file.write(encode(report))
    need(path.read_bytes() == encode(report), "result changed")
    print("Derived geometry verified", h.sha(path.read_bytes()))
    print(
        "Catalogue replayed" if opts.gaia else "Published catalogue counts only",
        report["transfer"],
    )
    for k, v in report["single"].items():
        print(k, v["scale"], v["nominal"])
    for pair in report["priority"]:
        row = report["pair"][pair]["wide"]
        print(pair, row["attained"], row["box"])


if __name__ == "__main__":
    main()
