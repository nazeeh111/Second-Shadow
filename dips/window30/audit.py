"""Recount every anonymized public challenge response without running the detector."""

import argparse
import hashlib
import itertools
import json
import random
import zlib
from functools import cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCES = {"fgs": (396111935, 25000), "ctio": (396111934, 10000)}
CASES = list(itertools.product(("linux", "macos"), [98, 108], [0, 125000], [1, 2, 4]))


def check(ok, label):
    if not ok:
        raise ValueError(label)


def digest(data):
    return hashlib.sha256(data).hexdigest()


@cache
def tail(k, p):
    """Reverse binomial summation, in integer millionths. Compare alpha/48."""
    check(0 < k <= 1024 and 0 <= p <= 10**6, "binomial parameters")
    if p == 0:
        return True
    value = total = p**1024
    bound = 10 ** (6 * 1024)
    for j in range(1024, k, -1):
        if total * 960 > bound:
            return False
        value = value * j * (10**6 - p) // ((1025 - j) * p)
        total += value
    return total * 960 <= bound


def endpoint(hits, ppm):
    check(type(ppm) is int and 0 <= ppm < 10**6, "confidence limit")
    if hits == 0:
        check(ppm == 0, "zero score")
    else:
        check(tail(hits, ppm) and not tail(hits, ppm + 1), "binomial lower bound")


def packed(obj):
    return (
        json.dumps(obj, sort_keys=True, allow_nan=False, separators=(",", ":")) + "\n"
    ).encode()


def decode(raw):
    stream = zlib.decompressobj()
    data = stream.decompress(raw, 64 << 20)
    check(stream.eof and not stream.unused_data, "incomplete or extra compressed data")
    result = json.loads(data)
    check(packed(result) == data, "noncanonical challenge")
    return result


def blank(gates, x):
    return any(abs(z - x) <= 100000 for z in gates)


def missing(spans, x):
    return any(
        (a < x or (start and a == x)) and (x < b or (end and b == x))
        for a, b, start, end in spans
    )


# Canonical uncompressed results from public replay 52178460814. Recompressing
# the same result on another platform can change the compressed bytes.
DEPOSIT = {
    "ctio": "60290ee682414f8beaeebb2f30abf79fd6deeeb3b7a9dbd150c73bd660b8ead7",
    "fgs": "496182f251cde1ec0b33a6c289a5a5d62bc5446bfb3c9bf07d2b6187351217bf",
}


def examine(screen):
    rows = screen["fractions_by_denominator"]
    check(set(rows) == {"1", "2", "4"}, "dilution cases")
    quiet = not screen["blank_tags_us"]
    complete = all(not rows[d]["samples"]["0"]["gaps"] for d in ("1", "2"))
    expected = (
        "REVIEW BLANK"
        if not quiet
        else ("CONDITIONAL REHEARSAL PASS" if complete else "INCOMPLETE COVERAGE")
    )
    check(screen["status"] == expected, "blank or baseline disposition")
    for row in rows.values():
        lim, miss = row["limit_us"], row["first_failure"]
        check(lim is None or (type(lim) is int and 0 <= lim <= 125000), "delay")
        check(row["censored"] is (lim == 125000), "delay cap")
        check(set(row["samples"]) == {"0", "30000", "125000"}, "missing lag")
        if lim == 125000:
            check(miss is None, "failure beyond cap")
            continue
        h = 0 if lim is None else lim + 1
        check(
            miss is not None
            and set(miss) == {"arrival_twice_us", "lag_us"}
            and type(miss["lag_us"]) is int
            and miss["lag_us"] == h
            and type(miss["arrival_twice_us"]) is int
            and 6000000 < miss["arrival_twice_us"] < 654000000,
            "failure witness",
        )
        # The gaps widen monotonically as delay increases. A claimed failure
        # must persist at every larger sampled delay.
        x2 = miss["arrival_twice_us"]
        for level, obs in row["samples"].items():
            if int(level) >= h:
                check(
                    any(2 * a < x2 < 2 * b for a, b, _, _ in obs["gaps"]),
                    "failure outside gap",
                )
            if int(level) == h:
                first = obs["gaps"][:1]
                check(first and sum(first[0][:2]) == x2, "first gap")


def validate(doc, source):
    """Recount answers and bind all unsampled thresholds to the deposited replay."""
    seed, step = SOURCES[source]
    data = doc["inputs"]
    check(
        doc["schema"] == "window30-transfer-1"
        and doc["field_credit"] is False
        and doc["field"] == "ABSTAIN"
        and doc["calibration"] == "archived_noise_synthetic_dips"
        and doc["plan"] == digest((HERE / "plan.md").read_bytes())
        and doc["detector_sha256"] == digest((HERE / "contrast.cpp").read_bytes())
        and data["source"] == source
        and data["step_us"] == step,
        "protocol or population",
    )
    ids = data["eligible"]
    if source == "fgs":
        check(
            data["sha256"]
            == "1aa50edcfb6aff799098cc809acb25906be0d9b47a01ef86392074fcac4f96d6"
            and ids == [4]
            and data["chunks"] == 6
            and data["tail"] == 10488
            and set(data["failed_rows"]) == {"0", "1", "2", "3", "5"},
            "HST screen",
        )
    else:
        check(
            data["sha256"]
            == "155e6db19e4340a95f5f41d5ad1f2b1ca37bcc63340987806e5a8feb3a5a11c2"
            and data["chunks"] == 3
            and data["tail_by_run"] == [15202, 6303]
            and ids == sorted(set(ids))
            and ids
            and sorted(ids + list(map(int, data["failed_rows"])))
            == [0, 626626, 659626],
            "CTIO screen",
        )
    windows = doc["windows"]
    check(set(windows) == set(map(str, ids)), "challenge windows")
    for item in windows.values():
        screen = item["screen"]
        check(
            screen["field"] == "ABSTAIN"
            and screen["field_credit"] is False
            and screen["arrival_us"] == [3000000, 327000000]
            and screen["lag_us"] == 0
            and screen["response_calibrated"] is False
            and screen["measurement_authenticated"] is False
            and screen["physical_false_exclusion_rate"] is None,
            "field credit",
        )
        examine(screen)
        for row in screen["fractions_by_denominator"].values():
            for lag, obs in row["samples"].items():
                residual = 324000000
                previous = 3000000
                for a, b, left, right in obs["gaps"]:
                    check(
                        previous <= a < b <= 327000000
                        and (not left or a == 3000000)
                        and (not right or b == 327000000)
                        and type(left) is type(right) is bool,
                        "invalid gap",
                    )
                    previous = b
                    residual -= b - a
                check(
                    obs["certified_us"] == residual
                    and (not obs["gaps"])
                    == (row["limit_us"] is not None and int(lag) <= row["limit_us"]),
                    "duration or lag",
                )
    rng = random.Random(seed)
    schedule = [(b, None, None, None) for b in ids]
    for i in range(1024):
        b = ids[rng.randrange(len(ids))]
        x = rng.randrange(3000000, 327000001)
        schedule.extend((b, x, case, i) for case in CASES)
    rng.shuffle(schedule)
    check(digest(packed(schedule)) == doc["jobs_sha256"], "different injection order")
    counts = {k: [0, 0, 0, 0, 0] for k in CASES}
    for request, tags in zip(schedule, doc["answers"], strict=True):
        b, x, key, _ = request
        check(
            tags == sorted(set(tags))
            and all(
                type(tag) is int
                and 2750000 <= tag - step // 2 <= 330000000 - step - 2750000
                and tag % step == step // 2
                for tag in tags
            ),
            "unattainable output",
        )
        view = windows[str(b)]["screen"]
        if key is None:
            check(tags == view["blank_tags_us"], "different control")
            continue
        sample = view["fractions_by_denominator"][str(key[-1])]["samples"][str(key[2])]
        certain = not missing(sample["gaps"], x)
        match = any(x - 100000 <= tag <= x + 100000 for tag in tags)
        check(match or not certain, "counterexample to certified recovery")
        C = counts[key]
        C[0 if match else (1 if tags else 2)] += 1
        C[3] += certain
        C[4] += blank(view["blank_tags_us"], x)
    for row, key in zip(doc["results"], CASES, strict=True):
        check(
            tuple(row[k] for k in ("profile", "speed_pct", "lag_us", "denominator"))
            == key,
            "changed trial label",
        )
        check(
            [
                row[k]
                for k in (
                    "matched",
                    "late_or_elsewhere",
                    "silent",
                    "guaranteed_draws",
                    "blank_already_on_time",
                )
            ]
            == counts[key]
            and sum(counts[key][:3]) == 1024,
            "incorrect counts",
        )
        endpoint(row["matched"], row["lower_ppm"])
    result = digest(packed(doc))
    check(result == DEPOSIT[source], "differs from published receipt")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", choices=SOURCES)
    parser.add_argument("--file", type=Path)
    args = parser.parse_args()
    path = args.file or HERE / (args.source + ".json.z")
    result = decode(path.read_bytes())
    print(
        args.source,
        len(result["answers"]),
        "responses independently recounted",
        validate(result, args.source),
    )
