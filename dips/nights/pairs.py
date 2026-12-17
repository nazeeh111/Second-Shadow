"""A second arithmetic check and a descriptive breakdown by recorded block.

Read the registered center pairs directly. Use neither reader's scoring,
draw or binomial routines. No photometry, absolute times or coordinates.
"""

import argparse
import base64
import hashlib
import json
import math
import random
import struct
import sys
import zlib
from collections import Counter
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
FIRST = "55810c77cbbee32f673488c96bcf1d26450a62d822d96e09d45aa658f26fabb7"
MASK = "7af6ac62a0ab7b95c1b63bfdad5aab493529906a6652d395409cd8ddbcc517f0"
UNIT = 1_000_000
SCALE = 2**96
N = 4096


def check(ok, why):
    if not ok:
        raise ValueError(why)


def h(data):
    return hashlib.sha256(data).hexdigest()


@lru_cache(None)
def mass_bounds(k, u, n=N):
    """Enclose an entire upper tail by rounding each operation outward."""
    check(0 < k <= n and 0 <= u < UNIT, "invalid endpoint")
    den = UNIT**n
    start = SCALE * math.comb(n, k) * u**k * (UNIT - u) ** (n - k)
    low = start // den
    high = -(-start // den)
    lo, hi = low, high
    for j in range(k + 1, n + 1):
        num = (n - j + 1) * u
        div = j * (UNIT - u)
        low = low * num // div
        high = -(-high * num // div)
        lo += low
        hi += high
    return lo, hi


def certify(k, value):
    if k == 0:
        check(value == 0, "zero count")
    else:
        check(
            1200 * mass_bounds(k, value)[1]
            <= SCALE
            < 1200 * mass_bounds(k, value + 1)[0],
            "floor not certified on adjacent grid points",
        )


def sample(g, n):
    # Replay Python's discrete choices without calling choice, shuffle or randrange.
    while True:
        x = g.getrandbits(n.bit_length())
        if x < n:
            return x


def classify(pair, time):
    x, z = pair
    if x == -1:
        return "quiet"
    if 2 * (time - 100000) <= x <= 2 * (time + 100000):
        return "first"
    if z >= 0 and 2 * (time - 100000) <= z <= 2 * (time + 100000):
        return "second_only"
    return "off_time_only"


def block_report():
    check(sys.version_info[:2] == (3, 14), "use Python 3.14")
    raw = (HERE / "replay.json").read_bytes()
    report = (HERE / "results.json").read_bytes()
    masks = (HERE / "masks.json").read_bytes()
    check(
        h(b"six-tables-v1\0" + raw + b"\0" + report) == FIRST and h(masks) == MASK,
        "expected first public commitment",
    )
    meta = json.loads(raw)
    main = json.loads(report)
    check(
        meta["late"] == {}
        and meta["records"] == 49239
        and meta["reference_scans"] == 855,
        "this descriptive check is specific to the disclosed complete trial",
    )
    records = zlib.decompress(base64.b64decode((HERE / "centers.b64").read_bytes()))
    check(
        h(records) == meta["decoded_sha256"] == main["decoded_sha256"]
        and len(records) == 8 * 49239,
        "center stream",
    )
    rows = iter(struct.iter_unpack("<2i", records))
    g = random.Random(3962026121711)
    results = {}
    total = Counter()
    for key, mask in sorted(json.loads(masks)["timing"].items()):
        idx = [v[0] for v in mask["eligible"]]
        published = main["tables"][key]
        if not idx:
            check(published == {"state": "no eligible block"}, "withheld recording")
            continue
        blanks = {i: next(rows) for i in idx}
        result = {
            i: {
                "block": i,
                "control_candidates": sum(t >= 0 for t in pair),
                "full": Counter(),
                "half": Counter(),
            }
            for i, pair in blanks.items()
        }
        first = sum(x >= 0 for x, _ in blanks.values())
        extra = sum(z >= 0 for _, z in blanks.values())
        check(
            (len(idx), first, extra, first + extra)
            == tuple(
                published[x]
                for x in ("blocks", "blank_first", "blank_extra", "reviews")
            ),
            "control totals",
        )
        total.update(blocks=len(idx), blank_first=first, blank_extra=extra)
        for _ in range(N):
            i = idx[sample(g, len(idx))]
            t = 3_000_000 + sample(g, 235_000_000)
            chance = classify(blanks[i], t) in ("first", "second_only")
            for name in ("full", "half"):
                tally = result[i][name]
                disposition = classify(next(rows), t)
                tally[disposition] += 1
                tally["n"] += 1
                if chance:
                    tally["control_matches"] += 1
                    if disposition in ("first", "second_only"):
                        tally["veto_" + disposition.split("_")[0]] += 1
        for name in ("full", "half"):
            cell = published[name]
            sums = Counter()
            for item in result.values():
                sums.update(item[name])
            for metric in (
                "n",
                "first",
                "second_only",
                "off_time_only",
                "quiet",
                "control_matches",
                "veto_first",
                "veto_second",
            ):
                check(sums[metric] == cell[metric], "recount " + key + " " + metric)
            good = sums["first"] - sums["veto_first"]
            rescue = sums["second_only"] - sums["veto_second"]
            check(
                (good, rescue, good + rescue)
                == tuple(
                    cell[v]
                    for v in ("credited_first", "credited_rescues", "credited_either")
                ),
                "credits",
            )
            certify(good, cell["lower_first_ppm"])
            certify(rescue, cell["lower_rescue_ppm"])
            certify(good + rescue, cell["lower_either_ppm"])
            certify(N - sums["quiet"], UNIT - cell["upper_quiet_ppm"])
            certify(N - sums["off_time_only"], UNIT - cell["upper_off_time_ppm"])
            check(
                cell["reject_if_silent"] == sums["quiet"]
                and cell["reject_if_neither_matches"]
                == sums["quiet"] + sums["off_time_only"]
                and cell["reject_if_first_wrong_or_absent"] == N - sums["first"],
                "rejections",
            )
            total.update(sums)
        results[key] = list(result.values())
    order = list(range(49239))
    for i in range(len(order) - 1, 0, -1):
        j = sample(g, i + 1)
        order[i], order[j] = order[j], order[i]
    check(
        h(struct.pack("<49239I", *order)) == meta["dispatch_sha256"]
        and next(rows, None) is None,
        "permutation or record coverage",
    )
    check(
        total["n"] == 49152 and total["blocks"] == 87 and len(results) == 6,
        "denominator",
    )
    return {
        "commitment": FIRST,
        "descriptive_only": True,
        "totals": dict(total),
        "by_table": results,
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--write", action="store_true", help="save a new post-study block summary"
    )
    save = p.parse_args().write
    result = block_report()
    raw = (json.dumps(result, indent=2, sort_keys=True) + "\n").encode()
    dest = HERE / "blocks.json"
    if save:
        with dest.open("xb") as f:
            f.write(raw)
    check(dest.read_bytes() == raw, "changed block decomposition")
    print(
        "Verified the first seal, every draw, dispatch and center classification, and 60 outward bounds."
    )
    print(result["totals"])


if __name__ == "__main__":
    main()
