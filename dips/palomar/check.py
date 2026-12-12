"""Offline confidence and pairing check, plus an optional independent mask reconstruction."""

import argparse
import csv
import ctypes
import hashlib
import io
import json
import math
import random
import subprocess
import sys
from decimal import Decimal
from pathlib import Path
from statistics import median

HERE = Path(__file__).resolve().parent
WORK = HERE.parents[1] / ".work/palomar"
RAW = "u0201_palomar_508cm_2200nm_counts-v-time_occult.tab"
STRICT = "8e98934312f0934eb8971e1cb5f71bdd208e63e55f0ab9ab42ea839f8d10ee92"
RESULT = "56fbd1b5e9c6c4c695201c192f9da50cee82fd6f6aca4bba174753c470353428"
N = 1024
GROUPS = (1, 5, 20)
CELLS = [(b, f) for b in (0.0, 1.0, 1.935) for f in (1, 0.5)]


def need(ok, message):
    if not ok:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def floor(k, p):
    """Compare each endpoint dyadic-free, summing the shorter exact tail."""
    need(
        type(k) is int and 0 <= k <= N and type(p) is int and 0 <= p < 1_000_000,
        "range",
    )
    if k == 0:
        return p == 0

    def accepted(q):
        d = 10**6
        # For few hits sum Pr(X < k) and take the complement. For many,
        # exchange successes and failures and sum Pr(n-X <= n-k).
        inverse = k > N // 2
        stop = (N - k) if inverse else k - 1
        a, b = (q, d - q) if inverse else (d - q, q)
        t = a**N
        total = t
        if a:
            for i in range(stop):
                t = t * (N - i) * b // ((i + 1) * a)
                total += t
        value = total if inverse else d**N - total
        return value * 360 <= d**N

    return accepted(p) and not accepted(p + 1)


def draws():
    ids = list(range(1, 9))
    trials = [(i, None, None, None, None) for i in ids]
    rng = random.Random(39620020729)
    for b, _ in CELLS[::2]:
        for r in range(N):
            slot = rng.randrange(8) + 1
            center = 3 + 235 * rng.random()
            trials.extend((slot, center, b, f, r) for f in (1, 0.5))
    rng.shuffle(trials)
    return trials


def inspect(r, original):
    need(
        r["domain"] == "conditional_infrared_ground_replay"
        and r["field"] == "ABSTAIN"
        and r["field_credit"] is r["absolute_time_verified"] is False
        and original["field_credit"] is False
        and r["inventory_sha256"] == STRICT,
        "domain confusion",
    )
    need(
        r["detector_sha256"] == sha((HERE.parent / "detector.py").read_bytes())
        and r["plan_sha256"] == sha((HERE / "recorded-times.md").read_bytes())
        and original["plan_sha256"] == sha((HERE / "plan.md").read_bytes()),
        "protocol",
    )
    need(
        original["windows"]["eligible"] == []
        and original["windows"]["reasons_per_block"]["spacing"] == 14,
        "retroactive strict qualification",
    )
    q = r["quality"]
    need(
        q["eligible"] == list(range(1, 9))
        and q["rejected"]
        == {"0": ["flag"], **{str(k): ["flag", "ring"] for k in range(9, 14)}}
        and q["sentinels"] == [999.999999],
        "quality population",
    )
    need(set(q["timing"]) == {str(i) for i in q["eligible"]}, "missing timing")
    for v in q["timing"].values():
        need(
            v["slope_denominator"] == 48199
            and v["max_residual_ceil_us"]
            == (v["max_residual_numerator_us"] + 48198) // 48199
            and v["max_residual_ceil_us"] <= 97
            and v["span_us"] in (241011900, 241012000),
            "time residual",
        )
    need(
        r["seed"] == 39620020729
        and r["schedule_sha256"]
        == sha("".join(json.dumps(t) + "\n" for t in draws()).encode()),
        "schedule",
    )
    need(r["injections"] == 18432 and r["groups"].keys() == {"1", "5", "20"}, "count")
    bits = {}
    for group in GROUPS:
        d = r["groups"][str(group)]
        need(
            d["controls"] == 8
            and d["alarms"] == (list(range(1, 9)) if group == 1 else []),
            "control alarms",
        )
        for (b, f), item in zip(CELLS, d["cells"], strict=True):
            mask = item["mask"]
            need(
                (b, f) == (item["impact"], item["fraction"])
                and len(mask) == 256
                and all(x in "0123456789abcdef" for x in mask),
                "cell or mask",
            )
            flags = [int(x) for x in reversed(f"{int(mask, 16):01024b}")]
            need(
                sum(flags) == item["hits"] and floor(sum(flags), item["lower_ppm"]),
                "wrong recovery or confidence bound",
            )
            bits[group, b, f] = flags
    for change, (g, h) in zip(r["paired"], [(1, 5), (1, 20), (5, 20)], strict=True):
        need((change["from"], change["to"]) == (g, h), "pair ordering")
        for (b, f), delta in zip(CELLS, change["changes"], strict=True):
            diff = [y - x for x, y in zip(bits[g, b, f], bits[h, b, f], strict=True)]
            need(
                delta == {"gain": diff.count(1), "loss": diff.count(-1)},
                "pair disagreement",
            )
    return bits


def reread(r, original):
    """Read delimited table as columns, without the original fixed offsets."""
    raw = (WORK / RAW).read_bytes()
    need(sha(raw) == original["tab_sha256"], "product digest")
    double = ctypes.c_double
    blocks = {}
    stream = csv.reader(io.TextIOWrapper(io.BytesIO(raw), encoding="ascii", newline=""))
    next(stream)
    last = None
    rejected = {}
    for block in range(14):
        times = []
        flux = []
        bad = set()
        for _ in range(48200):
            row = next(stream)
            need(len(row) == 15, "columns")
            now = Decimal(row[0]) * 1_000_000
            need(
                int(now) == now and (last is None or now - last in (5000, 5100)),
                "clock",
            )
            last = now
            times.append(int(now))
            if int(row[-1]) & ~1:
                bad.add("flag")
            if float(row[7]) <= 55000:
                bad.add("ring")
            need(int(row[-2]) > 0 and float(row[6]) > 30000, "missing bin")
            if not bad:
                flux.append(float(row[3]))
        if bad:
            rejected[str(block)] = sorted(bad)
            continue
        need(
            all(math.isfinite(v) and v != 999.999999 for v in flux)
            and len(flux) == 48200,
            "normalization",
        )
        expected = r["quality"]["timing"][str(block)]
        span = times[-1] - times[0]
        need(
            expected["span_us"] == span
            and max(
                abs(48199 * t - (48199 - j) * times[0] - j * times[-1])
                for j, t in enumerate(times)
            )
            == expected["max_residual_numerator_us"],
            "time fit",
        )
        dt = (double * 48200)(*((t - times[0] + 2500) / 1_000_000 for t in times))
        m = median(flux)
        need(m > 0, "nonpositive median")
        y = (double * 48200)(*(v / m for v in flux))
        blocks[block] = (dt, y)
    need(
        rejected == r["quality"]["rejected"]
        and list(blocks) == r["quality"]["eligible"]
        and sum(1 for _ in stream) == 20752,
        "incomplete comparison",
    )
    return blocks


def compiled():
    WORK.mkdir(parents=True, exist_ok=True)
    lib = WORK / "boxes.so"
    subprocess.run(
        [
            "cc",
            "-std=c99",
            "-Wall",
            "-Wextra",
            "-Werror",
            "-O3",
            "-ffp-contract=off",
            "-shared",
            "-fPIC",
            str(HERE / "boxes.c"),
            "-lm",
            "-o",
            str(lib),
        ],
        check=True,
    )
    test = ctypes.CDLL(str(lib)).replay
    ptr = ctypes.POINTER(ctypes.c_double)
    test.argtypes = [
        ctypes.c_int,
        ctypes.c_int,
        ptr,
        ptr,
        ctypes.c_double,
        ctypes.c_double,
        ptr,
    ]
    test.restype = ctypes.c_double
    return test


def replay(r, original, bits):
    sys.path.insert(0, str(HERE.parent / "disc"))
    from optics import build, read

    build()
    table = {b: (ctypes.c_double * 8001)(*v.data) for b, v in read(2)[1].items()}
    blocks = reread(r, original)
    scan = compiled()
    trials = draws()
    visited = 0
    for i, x, b, f, j in trials:
        for g in GROUPS:
            answer = scan(
                48200,
                g,
                *blocks[i],
                (1 - 10 ** (-0.52)) * (f or 0),
                x if x is not None else -1,
                table[b or 0],
            )
            need(math.isfinite(answer), "box scan failure")
            if x is None:
                need(
                    (answer >= 0) == (i in r["groups"][str(g)]["alarms"]),
                    "alarm disagreement",
                )
            else:
                need(
                    (abs(x - answer) <= 0.1) == bits[g, b, f][j],
                    "different classification",
                )
            visited += 1
        if visited % 3072 == 0:
            print(visited, "blind results verified", flush=True)
    need(visited == 18456, "replay size")
    print(
        "PASS independent C re-evaluation of every reported classification and control"
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--raw",
        action="store_true",
        help="re-read local PDS bins and verify with C box scans",
    )
    args = p.parse_args()
    raw = (HERE / "results.json").read_bytes()
    before = (HERE / "inventory.json").read_bytes()
    r = json.loads(raw)
    original = json.loads(before)
    masks = inspect(r, original)
    need(sha(raw) == RESULT and sha(before) == STRICT, "record drift")
    print(
        "PASS 18,432 conditional injections, 24 controls, 18 paired limits. Field ABSTAIN"
    )
    if args.raw:
        replay(r, original, masks)
