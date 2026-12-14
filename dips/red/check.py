"""Reconstruct the independent selection and blind outcome masks. No observing claim."""

import argparse
from collections import Counter
import csv
import ctypes as ct
from decimal import Decimal
from hashlib import sha256
import json
import math
from pathlib import Path
import random
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
WORK = ROOT.parents[1] / ".work/red"
CONTROL = (0, 1, 26, 27, 28)
CTIO = "u14_ctio_400cm_880nm_counts-v-time_occult"
SCHEDULE = "098931a559c0e3e31d7bc1d7a7ea8ee92d2a4265d810b5848d5358aa77899bdf"
SURVEY = "ea7e95dbe6b1ac87e43169e09150ac5ec8cd435588c2c634a434ab701ba3e996"
RESULT = "4c8e68ad57b6929af7e9b31a20ee7244ae678da9b9b37f0dec38a7fc5941058d"


def published(data):
    check(sha256(data).hexdigest() == RESULT, "different published masks or alarms")
    return json.loads(data)


N = 1024


def check(condition, message):
    if not condition:
        raise ValueError(message)


def pin(path):
    with path.open("rb") as stream:
        h = sha256()
        for data in iter(lambda: stream.read(1 << 20), b""):
            h.update(data)
        return h.hexdigest()


def lower_ok(k, ppm):
    check(
        type(k) is int and 0 <= k <= N and type(ppm) is int and 0 <= ppm < 10**6,
        "invalid probability",
    )
    if k == 0:
        return ppm == 0

    # Exact rational CDF complement by Horner recurrence on the shorter tail.
    def possible(q):
        size = 1_000_000
        high = k > N // 2
        count = N - k if high else k - 1
        a, b = (size - q, q) if high else (q, size - q)
        value = 0
        factor = 1
        for j in range(count, -1, -1):
            value = value * a + math.comb(N, j) * factor
            factor *= b
        value *= b ** (N - count)
        success = value if high else size**N - value
        return success * 320 <= size**N

    return possible(ppm) and not possible(ppm + 1)


def controls():
    check(pin(ROOT / "survey.json") == SURVEY, "survey changed")
    doc = json.loads((ROOT / "survey.json").read_bytes())
    check(
        doc["plan_sha256"] == pin(ROOT / "plan.md")
        and doc["products_sha256"] == pin(ROOT / "products.json")
        and doc["field_credit"] is False
        and doc["exclusion"] == "ABSTAIN"
        and set(doc["records"])
        == set(json.loads((ROOT / "products.json").read_bytes())),
        "wrong survey population",
    )
    for name, v in doc["records"].items():
        step = v["cadence_us"]
        width = (241000000 + step - 1) // step + 1
        check(
            step == v["dt_min_us"] == v["dt_max_us"]
            and v["block"] == width
            and divmod(v["rows"], width) == (v["full"], v["tail"])
            and tuple(v["eligible"]) == (CONTROL if name == CTIO else ())
            and v["allow_flag1"] == v["eligible"]
            and sum(v["flags"].values()) == v["rows"]
            and v["sample_bins"] == {"1": v["rows"]},
            "timing or eligibility mismatch",
        )
    return doc["records"]


def schedule():
    rng = random.Random(39619820422)
    series = [(i, None, None, None) for i in CONTROL]
    for j in range(N):
        block = CONTROL[rng.randrange(5)]
        center = 3 + 235 * rng.random()
        series.append((block, center, 1, j))
        series.append((block, center, 0.5, j))
    rng.shuffle(series)
    raw = (json.dumps(series, indent=2) + "\n").encode()
    check(sha256(raw).hexdigest() == SCHEDULE, "draws changed")
    return series


def verify(d):
    check(
        d["product"] == CTIO
        and d["survey"] == SURVEY
        and d["clock"] == pin(ROOT / "clock.md")
        and d["detector"] == pin(ROOT.parent / "detector.py")
        and d["field_credit"] is False
        and d["action"] == "ABSTAIN"
        and d["schedule_sha256"] == SCHEDULE
        and tuple(d["controls"]) == CONTROL
        and d["alarms"] == sorted(set(d["alarms"]))
        and set(d["alarms"]) <= set(CONTROL),
        "unbound detector control",
    )
    rows = schedule()
    outcomes = {}
    for f, cell in zip((1, 0.5), d["cells"], strict=True):
        h = cell["mask"]
        check(
            type(h) is str
            and h == f"{int(h, 16):0256x}"
            and len(h) == 256
            and int(h, 16).bit_count() == cell["hits"]
            and cell["draws"] == N
            and cell["fraction"] == f
            and lower_ok(cell["hits"], cell["lower_ppm"]),
            "count, probability or cell changed",
        )
        outcomes[f] = [int(k) for k in f"{int(h, 16):01024b}"[::-1]]
        per_block = []
        for i in CONTROL:
            values = [
                outcomes[f][j] for b, x, light, j in rows if b == i and light == f
            ]
            per_block.append([i, sum(values), len(values)])
        check(per_block == cell["by_window"], "incorrect time assignment")
    labels = [["neither", "half_only"], ["full_only", "both"]]
    expected = {entry: 0 for row in labels for entry in row}
    for a, b in zip(outcomes[1], outcomes[0.5], strict=True):
        expected[labels[a][b]] += 1
    check(expected == d["paired"], "different paired count")
    return outcomes


def selection(records):
    clean = {}
    for key, info in sorted(records.items()):
        raw = WORK / (key + ".tab")
        check(
            pin(raw) == info["tab_sha256"]
            and pin(WORK / (key + ".xml")) == info["xml_sha256"],
            "source drift",
        )
        n = info["block"]
        last = None
        reason = [set() for _ in range(info["full"])]
        with raw.open(newline="", encoding="ascii") as s:
            stream = csv.reader(s)
            next(stream)
            for j, row in enumerate(stream):
                check(len(row) == 15, "wrong width")
                now = Decimal(row[0]) * 1000000
                check(
                    int(now) == now
                    and (last is None or now - last == info["cadence_us"]),
                    "spacing mismatch",
                )
                last = now
                b = j // n
                if b >= len(reason):
                    continue
                r = reason[b]
                if int(row[13]) != 1:
                    r.add("bin")
                if int(row[14]) != 0:
                    r.add("flag1" if int(row[14]) == 1 else "flag_other")
                if not float(row[6]) > 30000:
                    r.add("sky")
                if not float(row[7]) > 55000:
                    r.add("ring")
                if info["cadence_us"] > 25000:
                    r.add("interval")
                if key == CTIO and b in CONTROL:
                    v = float(row[3])
                    check(math.isfinite(v) and v != 999.999999, "missing datum")
                    clean.setdefault(b, []).append(v)
            check(
                j + 1 == info["rows"]
                and [i for i, a in enumerate(reason) if not a] == info["eligible"]
                and Counter(k for subset in reason for k in subset) == info["failed"],
                "incorrect block selection",
            )
    check(
        tuple(clean) == CONTROL and all(len(v) == 24101 for v in clean.values()),
        "missing CTIO samples",
    )
    result = {}
    for k, flux in clean.items():
        median = sorted(flux)[12050]
        check(median > 0, "nonpositive center")
        result[k] = (ct.c_double * 24101)(*(x / median for x in flux))
    return result


def replay(records, masks, alarms):
    check(
        pin(ROOT.parent / "palomar/boxes.c")
        == "a0fcc6f51986a6f702055ad3e9f23000aafaf4c83156f9aea5a7a0e1ca1ec3b1",
        "C detector changed",
    )
    windows = selection(records)
    lib = WORK / "verify.so"
    subprocess.run(
        [
            "cc",
            "-Wall",
            "-Wextra",
            "-Werror",
            "-std=c99",
            "-ffp-contract=off",
            "-O3",
            "-shared",
            "-fPIC",
            str(ROOT / "verify.c"),
            "-lm",
            "-o",
            str(lib),
        ],
        check=True,
    )
    scan = ct.CDLL(str(lib)).red
    a = ct.POINTER(ct.c_double)
    scan.argtypes = [a, a, ct.c_double, ct.c_double]
    scan.restype = ct.c_double
    sys.path.insert(0, str(ROOT.parent / "disc"))
    from optics import build, read

    build()
    table = (ct.c_double * 8001)(*read(2)[1][1.0].data)
    answers = []
    for b, x, f, j in schedule():
        v = scan(windows[b], table, -1 if x is None else x, f or 0)
        check(math.isfinite(v), "failed scan")
        answers.append(v if v >= 0 else None)
        if x is None:
            check((v >= 0) == (b in alarms), "changed control")
        else:
            check(
                (abs(v - x) <= 0.100) == bool(masks[f][j]),
                "discrepancy on trial " + str(j),
            )
    print(
        "Eight file inventories, five controls and all 2048 classifications recounted"
    )
    return answers


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--raw", action="store_true")
    cli.add_argument("--fresh", action="store_true")
    opts = cli.parse_args()
    rec = controls()
    f = (WORK if opts.fresh else ROOT) / "result.json"
    result = published(f.read_bytes())
    masks = verify(result)
    if opts.raw:
        replay(rec, masks, result["alarms"])
    print("PASS conditional placement only, field ABSTAIN")
