"""Paired cadence sensitivity on a fixed PDS ground record. Never grants field credit."""

import argparse
import json
import math
import random
import sys
import xml.etree.ElementTree as ET
from bisect import bisect_left, bisect_right
from collections import Counter
from decimal import Decimal
from statistics import median

from archive import HERE, digest, inventory, need, obtain, save

sys.path.insert(0, str(HERE.parent / "disc"))
from optics import DEPTH, IMPACTS, build, read
from recovery import HASH, infer, lower

PLAN = "8cc67c4d45229ea2e66ff7f397ef15aae7b7f971caab404b21ab2570f896a35b"
INVENTORY = "8e98934312f0934eb8971e1cb5f71bdd208e63e55f0ab9ab42ea839f8d10ee92"
SEED = 39620020729
GROUPS = (1, 5, 20)
REPS = 1024
LIGHT = (1, 0.5)
EXPOSURE = 0.005


def sentinels(xml):
    root = ET.fromstring(xml)
    (field,) = [
        v
        for v in root.findall(".//{*}Field_Character")
        if v.findtext("{*}field_number") == "4"
    ]
    need(field.findtext("{*}name") == "Normalized Signal", "different photometry field")
    # PDS special constants label reserved values, not valid_minimum/maximum.
    return sorted(
        {
            float(node.text)
            for node in field.findall("{*}Special_Constants/*")
            if not node.tag.split("}")[-1].startswith("valid_")
        }
    )


def qualify(t, flag, count, sky, ring, previous):
    reasons = set()
    if previous is not None and t - previous not in (5000, 5100):
        reasons.add("clock")
    if flag not in (0, 1):
        reasons.add("flag")
    if count <= 0:
        reasons.add("samples")
    if not math.isfinite(sky) or sky <= 30_000:
        reasons.add("sky")
    if not math.isfinite(ring) or ring <= 55_000:
        reasons.add("ring")
    return reasons


def clean(values, missing):
    if not values or any(not math.isfinite(v) or v in missing for v in values):
        return None
    m = median(values)
    if m <= 0:
        return None
    return [v / m for v in values]


def reading(info, data, missing):
    spec = info["label"]
    length = info["windows"]["block_length"]
    full = info["windows"]["complete"]
    offset, size = spec["offset"], spec["size"]
    need(length == 48200 and full == 14 and spec["rows"] == 695552, "unexpected length")
    slices = {int(k): slice(a, b) for k, (_, a, b) in spec["fields"].items()}
    records = {}
    reason = {}
    stats = {}
    last = None
    for i in range(full):
        times = []
        rejected = set()
        start = offset + i * length * size
        for pos in range(start, start + length * size, size):
            row = data[pos : pos + size]
            stamp = Decimal(row[slices[1]].strip().decode("ascii")) * 1_000_000
            need(int(stamp) == stamp, "submicrosecond input")
            t = int(stamp)
            times.append(t)
            rejected.update(
                qualify(
                    t,
                    int(row[slices[15]]),
                    int(row[slices[14]]),
                    float(row[slices[7]]),
                    float(row[slices[8]]),
                    last,
                )
            )
            last = t
        if not rejected:
            try:
                norm = clean(
                    [
                        float(data[pos : pos + size][slices[4]])
                        for pos in range(start, start + length * size, size)
                    ],
                    missing,
                )
            except ValueError:
                norm = None
            if norm is None:
                rejected.add("normalization")
        if rejected:
            reason[str(i)] = sorted(rejected)
            continue
        delta = times[-1] - times[0]
        error = max(
            abs((t - times[0]) * (length - 1) - j * delta) for j, t in enumerate(times)
        )
        stats[str(i)] = {
            "span_us": delta,
            "slope_denominator": length - 1,
            "max_residual_numerator_us": error,
            "max_residual_ceil_us": (error + length - 2) // (length - 1),
        }
        records[i] = ([(t - times[0] + 2500) / 1_000_000 for t in times], norm)
    return records, {
        "eligible": list(records),
        "rejected": reason,
        "timing": stats,
        "sentinels": missing,
    }


def plan(ids):
    rng = random.Random(SEED)
    trials = [(i, None, None, None, None) for i in ids]
    if ids:
        for b in IMPACTS:
            for j in range(REPS):
                i = rng.choice(ids)
                center = rng.uniform(3, 238)
                trials.extend((i, center, b, f, j) for f in LIGHT)
    rng.shuffle(trials)
    return trials, digest("".join(json.dumps(k) + "\n" for k in trials).encode())


def average(data, group):
    need(group in GROUPS and len(data) % group == 0, "partial temporal bin")
    return (
        data[:]
        if group == 1
        else [
            math.fsum(data[i : i + group]) / group for i in range(0, len(data), group)
        ]
    )


def stream(trials, records, curves, group):
    samples = {
        i: (average(t, group), average(v, group)) for i, (t, v) in records.items()
    }
    for key in trials:
        i, x, b, f, _ = key
        t, y = samples[i]
        if x is None:
            yield key, t, y
            continue
        # Average the perturbed native samples, even at the ends of the support.
        native, flux = records[i]
        lo = bisect_left(native, x - 2.1)
        hi = bisect_right(native, x + 2.1)
        left, right = lo // group, (hi + group - 1) // group
        start, stop = left * group, right * group
        v = flux[start:stop]
        for j in range(lo, hi):
            v[j - start] -= DEPTH * f * curves[b](native[j] - x, EXPOSURE)
        values = y.copy()
        values[left:right] = average(v, group)
        yield key, t, values


def score(trials, records, curves, group):
    counts = Counter()
    masks = Counter()
    alarms = []
    seen = 0
    for key, guess in infer(stream(trials, records, curves, group)):
        i, x, b, f, j = key
        seen += 1
        if x is None:
            if guess is not None:
                alarms.append(i)
        else:
            counts[b, f] += 1
            if guess is not None and abs(guess - x) <= 0.100:
                masks[b, f] |= 1 << j
        if not seen % 512:
            print(group, "samples per bin,", seen, "replies", flush=True)
    need(
        seen == len(trials)
        and all(counts[b, f] == REPS for b in IMPACTS for f in LIGHT),
        "missing replies",
    )
    results = []
    for b in IMPACTS:
        for f in LIGHT:
            m = masks[b, f]
            k = m.bit_count()
            results.append(
                {
                    "impact": b,
                    "fraction": f,
                    "hits": k,
                    "mask": f"{m:0256x}",
                    "lower_ppm": lower(k, REPS, 18),
                }
            )
    print(
        "Grouping",
        group,
        "hits",
        [r["hits"] for r in results],
        "alarms",
        sorted(alarms),
        flush=True,
    )
    return {"controls": len(records), "alarms": sorted(alarms), "cells": results}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--fetch", action="store_true")
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    need(sys.version_info[:2] == (3, 14), "use Python 3.14")
    need(digest((HERE / "recorded-times.md").read_bytes()) == PLAN, "plan changed")
    need(
        digest((HERE / "inventory.json").read_bytes()) == INVENTORY,
        "prior selection changed",
    )
    for name, pin in {
        "field.c": "c4d0a44f4bb4fda4018323f5c59850864c38d55fc8e0f18680c20a65b1b081eb",
        "optics.py": "65e03178a2955f4f3788afdd6ec83d944b2999c326bf48f1b54ce95f9052b5c9",
        "recovery.py": "fc72fde8bcfaed1d7736d7119189f08fbec18cc3a2c473cd2d02042f56a66cbf",
    }.items():
        need(
            digest((HERE.parent / "disc" / name).read_bytes()) == pin, "changed optics"
        )
    info, data = inventory(args.fetch)
    save("inventory.json", info, True)
    rec, quality = reading(info, data, sentinels(obtain("xml", False)))
    del data
    print("Timing and selection", json.dumps(quality, sort_keys=True), flush=True)
    trials, commitment = plan(list(rec))
    out = {
        "domain": "conditional_infrared_ground_replay",
        "field": "ABSTAIN",
        "field_credit": False,
        "absolute_time_verified": False,
        "plan_sha256": PLAN,
        "inventory_sha256": INVENTORY,
        "schedule_sha256": commitment,
        "detector_sha256": HASH,
        "seed": SEED,
        "quality": quality,
        "injections": 0,
        "groups": {},
        "paired": [],
    }
    if rec:
        build()
        curves = read(2)[1]
        for group in GROUPS:
            out["groups"][str(group)] = score(trials, rec, curves, group)
            out["injections"] += len(trials) - len(rec)
        for a, b in ((1, 5), (1, 20), (5, 20)):
            before = out["groups"][str(a)]["cells"]
            after = out["groups"][str(b)]["cells"]
            transitions = []
            for x, y in zip(before, after, strict=True):
                u, v = int(x["mask"], 16), int(y["mask"], 16)
                transitions.append(
                    {"gain": (v & ~u).bit_count(), "loss": (u & ~v).bit_count()}
                )
            out["paired"].append({"from": a, "to": b, "changes": transitions})
    print(save("results.json", out, args.check).decode())


if __name__ == "__main__":
    main()
