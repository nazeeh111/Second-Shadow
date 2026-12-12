"""Read the published bit masks without running the injector or the detection code."""

import argparse
import hashlib
import json
import random
import re
import struct
from math import comb
from pathlib import Path
from statistics import median

HERE = Path(__file__).resolve().parent
RAW = HERE.parents[1] / ".work/fgs/candidate.fits"
SCALE = 10**6
DURATIONS = {20: 1024, 241: 256}
IMPACTS = (0.0, 1.0, 1.935)
RECORD = "925fd1c1e703e22290d1d7df21087b0c98ca4740d239c54e75ccf2d1a644481f"
FITS = "1aa50edcfb6aff799098cc809acb25906be0d9b47a01ef86392074fcac4f96d6"
SCHEDULE = "57dd8f411e98f38500053323f11489c783b574bd12d64f740c3bfebdf2ab0d7f"


def need(ok, message):
    if not ok:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def tail_below(k, n, u):
    """P(successes >= k | p = u/1e6) <= 0.05/24, by summing failure counts."""
    need(0 < k <= n and 0 <= u <= SCALE, "domain of tail calculation")
    numerator = sum(
        comb(n, j) * u ** (n - j) * (SCALE - u) ** j for j in range(n - k + 1)
    )
    return 480 * numerator <= SCALE**n


def perfect_need(cells=24, misses=0):
    """Minimum total trials for a 99% lower endpoint with the given fixed miss count."""
    need(
        type(cells) is int and cells >= 1 and type(misses) is int and 0 <= misses <= 8,
        "sample-size arguments",
    )

    def enough(n):
        # Pr(misses or fewer failures | p = .99)
        return (
            20 * cells * sum(comb(n, j) * 99 ** (n - j) for j in range(misses + 1))
            <= 100**n
        )

    left, right = misses, misses + 1
    while not enough(right):
        right *= 2
    while right - left > 1:
        mid = (left + right) // 2
        if enough(mid):
            right = mid
        else:
            left = mid
    return right


def check_stream(data, raw):
    """Optional second FITS reader, limited to the exact archived array."""
    need(digest(raw) == FITS, "unexpected raw FITS")
    # Slice a single flat signed big-endian array by stride, rather than loading
    # four channels independently. The immutable primary header is seven blocks.
    n = 89688
    channels = struct.unpack_from(f">{4 * n}i", raw, 2880 * 7)
    sums = []
    invalid = set()
    for i in range(n):
        values = channels[i::n]
        sums.append(sum(values))
        if min(values) < 0 or max(values) > 65535:
            invalid.add(i)
    for d in DURATIONS:
        view = data["windows"][str(d)]
        block = d * 40
        kept = []
        failures = {}
        medians = []
        for j in range(n // block):
            i = j * block
            v = sums[i : i + block]
            bad = len(invalid.intersection(range(i, i + block)))
            zero = sum(s <= 0 for s in v)
            if bad or zero:
                failures[str(j)] = {"out_of_range": bad, "nonpositive": zero}
            else:
                kept.append(j)
                medians.append(median(v))
        need(
            failures == view["rejected"]
            and kept == view["eligible"]
            and [min(medians), max(medians)] == view["median_range"],
            "incorrect baseline construction",
        )


def check(data):
    need(
        data["domain"] == "conditional_raw_spacecraft_telemetry"
        and data["target"] == "NGC4151"
        and data["rootname"] == "F64Y0106M"
        and data["field"] == "ABSTAIN"
        and data["field_credit"] is False
        and data["absolute_timing_verified"]
        is data["stellar_baseline_verified"]
        is False,
        "invalid evidence domain",
    )
    need(
        data["source_sha256"] == FITS
        and data["cadence_ms"] == 25
        and data["plan_sha256"] == digest((HERE / "plan.md").read_bytes())
        and data["detector_sha256"]
        == digest((HERE.parent / "detector.py").read_bytes()),
        "source commitment",
    )
    need(
        data["selection_seed"] == 396401221 and data["count_seed"] == 20001029396,
        "seed mismatch",
    )
    rng = random.Random(396401221)
    order = []
    for d, n in DURATIONS.items():
        view = data["windows"][str(d)]
        complete, left = divmod(89688, 40 * d)
        expected = (
            [i for i in range(112) if i not in {0, 1, 19, 40, 51, 58, 62, 64, 84, 106}]
            if d == 20
            else [2, 6]
        )
        need(
            view["complete_blocks"] == complete
            and view["discarded_samples"] == left
            and view["eligible"] == expected
            and sorted(expected + list(map(int, view["rejected"])))
            == list(range(complete)),
            "blocks or missing data changed",
        )
        need(
            view["control_alarms"] == ([4] if d == 20 else []), "control record changed"
        )
        order.extend((d, i, None, None, None, None, None) for i in expected)
        for impact in IMPACTS:
            for k in range(n):
                i = expected[rng.randrange(len(expected))]
                centre = 3 + (d - 6) * rng.random()
                for light in (1, 0.5):
                    for mode in ("additive", "counts"):
                        order.append((d, i, centre, impact, light, mode, k))
    rng.shuffle(order)
    h = digest("".join(json.dumps(key) + "\n" for key in order).encode())
    need(
        h == data["schedule_sha256"] == SCHEDULE and len(order) == 15464,
        "schedule drift",
    )
    total = 0
    cases = {(d, b, f) for d in DURATIONS for b in IMPACTS for f in (1, 0.5)}
    flips = 0
    for row in data["pairs"]:
        key = (row["seconds"], row["impact_km"], row["light"])
        need(key in cases, "duplicate or unknown cell")
        cases.remove(key)
        n = row["n"]
        need(n == DURATIONS[key[0]], "changed denominator")
        truth = []
        for label in ("additive", "counts"):
            obj = row[label]
            need(
                re.fullmatch("[0-9a-f]{" + str(n // 4) + "}", obj["mask"]),
                "invalid success mask",
            )
            # Use row order rather than population count and mask arithmetic.
            bits = [
                (int(obj["mask"][-1 - i // 4], 16) >> (i % 4)) & 1 for i in range(n)
            ]
            k = sum(bits)
            need(k == obj["matches"] and k >= n - 20, "wrong hit count")
            p = obj["lower_ppm"]
            need(
                type(p) is int and tail_below(k, n, p) and not tail_below(k, n, p + 1),
                "incorrect limit",
            )
            total += n
            truth.append(bits)
        diffs = [y - x for x, y in zip(*truth, strict=True)]
        need(
            row["counts_gained"] == diffs.count(1)
            and row["counts_lost"] == diffs.count(-1),
            "paired result",
        )
        flips += sum(abs(x) for x in diffs)
    need(not cases and total == data["injections"] == 15360, "omitted trial")
    return flips


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--raw", action="store_true", help="also validate the local FITS data"
    )
    opts = p.parse_args()
    blob = (HERE / "results.json").read_bytes()
    data = json.loads(blob)
    flips = check(data)
    need(digest(blob) == RECORD, "different from the published Linux job")
    if opts.raw:
        check_stream(data, RAW.read_bytes())
    print("PASS 15,360 injections, 104 controls, 24 simultaneous confidence bounds.")
    print("Paired classification changes", flips)
    print(
        "Conditional 99% lower limit with zero misses requires",
        perfect_need(),
        "trials per cell.",
    )
    print("Field ABSTAIN")
