"""Check moving-projection upper and lower bounds independently of the placement solver."""

import argparse
import csv
import io
import json
from fractions import Fraction as Q
from hashlib import sha256
from itertools import combinations, pairwise, product
from pathlib import Path

from .earth import PI, need, plane

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
LOCKS = {
    "geometry.py": "4c9fa6119c399a67fadce8b9b7de63aabd08be58eb68518dfa67dce7798b0e1b",
    "transit/plan.md": "b00e7fd380b1d15e478bde3ff4dd1f7e9f0f327a42ad57e445384fc3d780be90",
    "protocol.md": "f6961f76b275beedd5f5feb3a3df44201f6d5195733bbc60f7b04540f1d066fa",
    "event.json": "fd7804339fecfd84d7583732124e0ce65617ef8a86bc834614fc96e5d7ac27a8",
    "forecast.json": "80bdd37c1412cdd5c9ddeadc9e76a72439a3ade0d31321a21e384817781850f7",
}
SUPPORT = {"south": (-91, -85, 94, 5), "north": (65, 73, 109, 6)}
RATE = 2 * PI.hi / (14 * 3600)
SPEED = 126 * RATE
SITE = Q("0.05")
GATE = 1 - SITE
UTC = ["2026-12-21T00:36:00Z", "2026-12-21T00:40:01Z"]


def read():
    for name, h in LOCKS.items():
        need(sha256((ROOT / name).read_bytes()).hexdigest() == h, "changed " + name)
    event = json.loads((ROOT / "event.json").read_bytes(), parse_float=str)
    return (
        event,
        json.loads((HERE / "certificate.json").read_bytes()),
        (HERE / "simulated.csv").read_bytes(),
    )


def inputs(event, doc, raw):
    need(
        doc["plan_sha256"] == LOCKS["transit/plan.md"]
        and doc["event_sha256"] == LOCKS["event.json"]
        and doc["sites_sha256"] == sha256(raw).hexdigest()
        and doc["field"] == "ABSTAIN"
        and doc["observations"] == 0
        and doc["status"] == "hypothetical_crossing"
        and [doc["record_start"], doc["record_stop"]] == UTC
        and Q(doc["conditional_bound"]) == Q(1 + 2 + 1, 100) <= Q(1, 20),
        "wrong source or application",
    )
    project = plane(event)
    rows = list(csv.DictReader(io.StringIO(raw.decode("ascii"))))
    names = [x["ID"] for x in rows]
    need(
        len(rows) == len(set(names)) == 22 and names == doc["full"], "station inventory"
    )
    groups = {}
    stations = {}
    ordered = []
    for region, (_, _, _, n) in SUPPORT.items():
        seq = []
        targets = doc["design_targets_km"][region]
        need(len(targets) == n, "center list")
        for i in range(1, n + 1):
            options = []
            for column, meridian in [("A", 8), ("B", Q("8.25"))]:
                sid = column + region[0].upper() + str(i)
                row = rows[len(stations)]
                need(
                    row["ID"] == sid
                    and row["band"] == region
                    and int(row["position"]) == i
                    and row["status"] == "SIMULATED"
                    and Q(row["lon_E"]) == meridian,
                    "meridian or metadata",
                )
                point = project(row)
                need(
                    (point["y"] - Q(targets[i - 1])).mag() < Q(".00006"),
                    "center residual",
                )
                stations[sid] = point
                options.append(sid)
            seq.append(options)
        groups[region] = seq
        ordered.extend(seq)
    need(
        ordered == doc["columns"] and doc["primary"] == [a for a, b in ordered],
        "unverified assignment",
    )
    return groups, stations


def gap(s, t, u, motion):
    # Compare u_i = crossing minus local zero. The orbit is common, so
    # the unknown along translation cancels. The two site errors need not.
    delta = (s["t"] - t["t"]).mag()
    speed = min(s["vx"].lo, t["vx"].lo)
    slip = (2 * SITE + SPEED * delta + u * (s["vx"] - t["vx"]).mag()) / (speed - SPEED)
    diff = u * (s["vy"] - t["vy"]).mag() + slip * s["vy"].mag()
    worst = t["y"].hi - s["y"].lo + 2 * SITE + diff + motion * (delta + slip)
    return 2 - worst


def millimeters(q):
    return int(q * 1_000_000 // 1)


def proof(region, sequence, stations):
    lo, hi, cap, n = SUPPORT[region]
    need(len(sequence) == n and SPEED < Q(".016"), "motion inputs")
    # A circular orbit has orthogonal displacement and velocity. Its
    # normal component and its normal speed / angular speed share one disk.
    minimum = min(abs(lo), abs(hi)) - 42 * SPEED
    need(minimum > 0 and minimum**2 + cap**2 > 126**2, "projection envelope")
    motion = RATE * cap
    margin = Q(".000001")
    u = (cap + 10 + SITE) / Q("14.79") + margin
    need(0 < u < 9, "crossing bracket")
    window = []
    for pair in sequence:
        for ident in pair:
            z = stations[ident]
            left = z["t"].lo - u
            right = z["t"].hi + u
            need(
                -42 < left - Q(1, 8) < right + Q(1, 8) < -18 and z["vy"].lo > motion,
                "time domain or normal derivative",
            )
            window.append((left, right))
    # The endpoint inequalities concern the signed residual, station
    # minus satellite. At negative t, |t| = -t. Keep u's sign here.
    slack = {}
    for a, b in product(sequence[0], sequence[-1]):
        first, last = stations[a], stations[b]
        smallest = lo - 1 + motion * first["t"].lo - (first["vy"].hi - motion) * u
        largest = hi + 1 - motion * last["t"].lo + (last["vy"].hi + motion) * u
        slack[a] = GATE + smallest - first["y"].hi
        slack[b] = GATE + last["y"].lo - largest
    adjacent = {}
    for x, y in pairwise(sequence):
        for a, b in product(x, y):
            adjacent[a + "-" + b] = gap(stations[a], stations[b], u, motion)
    need(min(slack.values()) > 0 and min(adjacent.values()) > 0, "uncertified gap")
    return {
        "end_slack_mm": {k: millimeters(v) for k, v in slack.items()},
        "step_slack_mm": {k: millimeters(v) for k, v in adjacent.items()},
        "crossings_within_s": [
            min(a for a, b in window) // 1,
            -(-max(b for a, b in window) // 1),
        ],
    }


def packing(doc, stations):
    # Witness (100 sin wt, q cos wt, sqrt(100^2-q^2) cos wt), with
    # q in one initial band and a constant normal path adjustment.
    centers = doc["lower_bound_witnesses_km"]
    need(centers == list(range(-92, -83, 2)) + list(range(64, 75, 2)), "wrong packing")
    need(Q("14.50") - Q(".47") > SPEED, "multiple roots possible")
    # Every site has at most one matching instant, the same across the
    # witnesses. At e_x=0 an arbitrary e_y must be tolerable independently.
    bands = []
    for h in centers:
        lo, hi, _, _ = SUPPORT["south" if h < 0 else "north"]
        q = min(hi, max(h, lo))
        need(abs(h - q) <= 1 and q * q <= 100**2, "infeasible witness")
        bands.append((q, h - q))
    for (a, da), (b, db) in combinations(bands, 2):
        # cos(wt) >= 1 - (wt)^2/2, and both summands are nondecreasing here.
        need(
            b >= a and (b - a) * (1 - (137 * RATE) ** 2 / 2) + db - da > 2 * GATE,
            "one site might robustly cover two witnesses",
        )
    # For these particular meridians, show which pair is forced at every
    # witness. The actual along displacement is at most 100 w |t|.
    need(Q("14.79") * Q(".04") > 100 * RATE * 42, "witness root enclosure")
    drift = Q(".0199") * Q(".04") + 100 * (RATE * 42) ** 2 / 2
    pairs = {}
    for h, pair in zip(centers, doc["columns"], strict=True):
        for name, x in stations.items():
            delta = x["y"] - h
            if name in pair:
                need(delta.mag() + drift < GATE, "assigned witness misses")
            else:
                need(
                    delta.lo - drift > 1 + SITE or delta.hi + drift < -(1 + SITE),
                    "unintended witness coverage",
                )
        pairs[str(h)] = pair
    return pairs


def exposure():
    tau = Q(1, 8)
    # Geometric containment for a point source throughout the central 250 ms.
    d2 = ((Q("14.81") + SPEED) * tau) ** 2 + (1 + (Q(".0199") + SPEED) * tau) ** 2
    need(d2 < Q("2.15") ** 2, "geometric chord too short")
    need(
        65 - 42 * SPEED - 1 - (Q(".0199") + SPEED) * tau > Q("19.70"),
        "primary can overlap",
    )
    # A 26 ms logged inter-center bound throughout the window gives a floor.
    inside = 2 * (tau - Q(".005") - Q(".025") / 2)
    need(inside > 8 * Q(".026"), "full exposures")
    return {
        "guaranteed_geometric_ms": 250,
        "full_exposures": 8,
        "sensitivity_earned": False,
    }


def analyze(event, doc, raw):
    groups, stations = inputs(event, doc, raw)
    geometry = {reg: proof(reg, seq, stations) for reg, seq in groups.items()}
    witnesses = packing(doc, stations)

    def evaluate(ids):
        need(len(ids) == len(set(ids)) and set(ids) <= set(stations), "invalid mask")
        lost = [
            int(target)
            for target, pair in witnesses.items()
            if not set(ids).intersection(pair)
        ]
        return {
            "uncovered_witnesses_km": lost,
            "conditional_upper": "1" if lost else "1/25",
        }

    first = doc["primary"]
    full = doc["full"]
    deletions = {}
    for a, b in doc["columns"]:
        mask = [i for i in first if i != a]
        deletions[a] = {
            "removed": evaluate(mask),
            "with_" + b: evaluate([*mask, b]),
            "both_out": evaluate([i for i in full if i not in (a, b)]),
        }
    singles = sum(
        evaluate([z for z in full if z != a])["conditional_upper"] == "1/25"
        for a in full
    )
    substitute = sum(
        evaluate(ids)["conditional_upper"] == "1/25" for ids in product(*doc["columns"])
    )
    need(singles == 22 and substitute == 2048, "coverage count")
    return {
        "field": "ABSTAIN",
        "observations": 0,
        "scope": "simulated_moving_projection",
        "cost": {
            "minimum": len(witnesses),
            "after_any_one_loss": 2 * len(witnesses),
            "gap": 0,
        },
        "exposure": exposure(),
        "geometry": geometry,
        "witnesses": witnesses,
        "primary": evaluate(first),
        "single_loss_checks": singles,
        "full_transect_losses": {
            k: evaluate([z for z in full if z[0] != k]) for k in "AB"
        },
        "deletions": deletions,
        "one_per_pair_masks": substitute,
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write", action="store_true")
    values = analyze(*read())
    data = (json.dumps(values, indent=2, sort_keys=True) + "\n").encode()
    target = HERE / "proof.json"
    if cli.parse_args().write:
        with target.open("xb") as f:
            f.write(data)
    need(target.read_bytes() == data, "edited certificate output")
    print(
        values["cost"], "ABSTAIN", values["one_per_pair_masks"], "simulated assignments"
    )
    for band, r in values["geometry"].items():
        print(
            band,
            min(r["end_slack_mm"].values()),
            min(r["step_slack_mm"].values()),
            "mm lower limits on residual margins",
        )
