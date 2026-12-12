"""Blind conditional detector replay at 40 Hz. No camera, spacecraft or field credit."""

import argparse
import hashlib
import json
import math
import random
import sys
from collections import Counter
from statistics import median

from telemetry import (
    CADENCE,
    DIGEST,
    HERE,
    NAME,
    ROOT,
    WORK,
    acquire,
    blocks,
    parse,
    require,
)

sys.path.insert(0, str(ROOT / "dips/disc"))
from optics import DEPTH, IMPACTS, build, read
from recovery import HASH, infer, lower

SEED = 396401221
NOISE_SEED = 20001029396
CONFIG = ((20, 1024), (241, 256))
MODELS = ("additive", "counts")
FRACTIONS = (1, 0.5)
PINS = {
    "disc/field.c": "c4d0a44f4bb4fda4018323f5c59850864c38d55fc8e0f18680c20a65b1b081eb",
    "disc/optics.py": "65e03178a2955f4f3788afdd6ec83d944b2999c326bf48f1b54ce95f9052b5c9",
    "disc/recovery.py": "fc72fde8bcfaed1d7736d7119189f08fbec18cc3a2c473cd2d02042f56a66cbf",
    "detector.py": "fcbddd851d9581dae7544d1e57c842828f6fd42b2952fcb1e2f1b978f4406d88",
}
RESULT = HERE / "results.json"


def verify():
    require(sys.version_info[:2] == (3, 14), "use Python 3.14 for the frozen RNG")
    for name, expected in PINS.items():
        require(
            hashlib.sha256((ROOT / "dips" / name).read_bytes()).hexdigest() == expected,
            name + " changed",
        )
    require(PINS["detector.py"] == HASH, "detector drift")


def plan(channels):
    rng = random.Random(SEED)
    schedule = []
    raw = {}
    contexts = {}
    selection = hashlib.sha256()
    for duration, n in CONFIG:
        available, context = blocks(channels, duration)
        contexts[str(duration)] = context
        if not available:
            continue
        for k, counts in available.items():
            norm = median(counts)
            raw[duration, k] = (counts, norm, [v / norm for v in counts])
            schedule.append((duration, k, None, None, None, None, None))
        context["median_range"] = [
            min(median(c) for c in available.values()),
            max(median(c) for c in available.values()),
        ]
        for impact in IMPACTS:
            for rep in range(n):
                k = rng.choice(context["eligible"])
                center = rng.uniform(3, duration - 3)
                for f in FRACTIONS:
                    for model in MODELS:
                        schedule.append((duration, k, center, impact, f, model, rep))
    rng.shuffle(schedule)
    for key in schedule:
        selection.update((json.dumps(key) + "\n").encode("ascii"))
    return schedule, raw, contexts, selection.hexdigest()


def shoot(value, loss, rng):
    require(value > 0 and math.isfinite(loss) and loss <= 1, "invalid count transform")
    if loss >= 0:
        return rng.binomialvariate(value, 1 - loss) if loss else value
    # Count arrivals in an interval of length equal to the requested mean.
    # Exponential waiting times avoid underflow in exp(-mean).
    extra = 0
    remain = -value * loss
    while True:
        remain -= rng.expovariate(1)
        if remain < 0:
            return value + extra
        extra += 1


def stream(schedule, raw, fields):
    noise = random.Random(NOISE_SEED)
    times = {n: [(i + 0.5) * CADENCE for i in range(n * 40)] for n, _ in CONFIG}
    for key in schedule:
        duration, k, center, impact, f, model, _ = key
        t = times[duration]
        counts, norm, baseline = raw[duration, k]
        if center is None:
            yield key, t, baseline
            continue
        y = baseline.copy()
        a = math.floor((center - 2.1) * 40)
        b = math.ceil((center + 2.1) * 40)
        require(0 <= a < b <= len(y), "unbounded template")
        for j in range(a, b):
            loss = round(DEPTH * f * fields[impact](t[j] - center, CADENCE), 10)
            if model == "additive":
                y[j] -= loss
            else:
                y[j] = shoot(counts[j], loss, noise) / norm
        yield key, t, y


def summarize(n, a, b):
    require(0 <= a < 1 << n and 0 <= b < 1 << n, "bad mask")
    records = {}
    for model, mask in zip(MODELS, (a, b), strict=True):
        k = mask.bit_count()
        records[model] = {
            "matches": k,
            "lower_ppm": lower(k, n, 24),
            "mask": f"{mask:0{n // 4}x}",
        }
    return {
        **records,
        "counts_gained": (b & ~a).bit_count(),
        "counts_lost": (a & ~b).bit_count(),
    }


def run(channels):
    schedule, raw, contexts, commitment = plan(channels)
    fields = read(2)[1]
    scores = Counter()
    masks = Counter()
    alarms = {n: [] for n, _ in CONFIG}
    print("Schedule", len(schedule), commitment, flush=True)
    for i, (key, guess) in enumerate(infer(stream(schedule, raw, fields)), 1):
        duration, k, center, impact, f, model, rep = key
        if center is None:
            if guess is not None:
                alarms[duration].append(k)
        else:
            record = duration, impact, f, model
            scores[record] += 1
            if guess is not None and abs(guess - center) <= 0.100:
                masks[record] |= 1 << rep
        if i % 1000 == 0:
            print(i, "detector replies", flush=True)
    results = []
    for duration, n in CONFIG:
        contexts[str(duration)]["control_alarms"] = sorted(alarms[duration])
        if not contexts[str(duration)]["eligible"]:
            continue
        for impact in IMPACTS:
            for f in FRACTIONS:
                pair = [(duration, impact, f, m) for m in MODELS]
                require(all(scores[k] == n for k in pair), "incomplete trials")
                results.append(
                    dict(
                        seconds=duration,
                        impact_km=impact,
                        light=f,
                        n=n,
                        **summarize(n, *(masks[k] for k in pair)),
                    )
                )
    return {
        "domain": "conditional_raw_spacecraft_telemetry",
        "field": "ABSTAIN",
        "field_credit": False,
        "target": "NGC4151",
        "rootname": NAME,
        "cadence_ms": 25,
        "absolute_timing_verified": False,
        "stellar_baseline_verified": False,
        "source_sha256": DIGEST,
        "detector_sha256": HASH,
        "plan_sha256": hashlib.sha256((HERE / "plan.md").read_bytes()).hexdigest(),
        "schedule_sha256": commitment,
        "selection_seed": SEED,
        "count_seed": NOISE_SEED,
        "injections": sum(scores.values()),
        "windows": contexts,
        "pairs": results,
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--fetch", choices=("nasa", "mirror", "github"))
    p.add_argument(
        "--reuse-optics",
        action="store_true",
        help="reuse local finer table after a fresh disk replay",
    )
    p.add_argument(
        "--check", action="store_true", help="compare to the checked-in counts"
    )
    a = p.parse_args()
    verify()
    channels = parse(acquire(a.fetch))
    if not a.reuse_optics:
        build()
    result = run(channels)
    dest = WORK / "results.json"
    dest.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    if a.check:
        require(json.loads(RESULT.read_bytes()) == result, "changed FGS replay")
    print(dest, result["injections"], "injections. Field credit false.")
    for r in result["pairs"]:
        print(
            r["seconds"],
            r["impact_km"],
            r["light"],
            r["additive"]["matches"],
            r["counts"]["matches"],
            r["n"],
        )


if __name__ == "__main__":
    main()
