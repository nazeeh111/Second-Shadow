"""Check the half-light two-pole claims, with independent knot and interior flags."""

import argparse
import base64
import hashlib
import itertools
import json
import math
import struct
import subprocess
import sys
import zlib
from array import array
from decimal import Decimal
from fractions import Fraction
from functools import reduce

from dips.nights import opus

from . import response, sharp, source, timegate
from .source import HERE, need, seal

STUDY = "f24606d130fa58ef686b1c85383e19981d18a793"
RAW = "ae48702116eda73963fa122e86e7e55291eabd675da1c8cd85f14e489dda5c26"
SCALE = 10**15
EXP = 10**21
N = 24101
PORTS = ("linux", "macos")


def references():
    data = (HERE / "sharp.json").read_bytes()
    need(seal(data) == RAW, "registered output changed")
    doc = json.loads(data)
    sharp.verify(doc)
    return doc


def slopes(port):
    raw = (HERE.parent / "gaps" / (port + "-profile.b64")).read_bytes()
    values = struct.unpack("<8001d", zlib.decompress(base64.b64decode(raw)))
    d = 10**18
    a = 698004827959798380
    need((d - a - 1) ** 25 * 10**13 < d**25 < (d - a) ** 25 * 10**13, "depth interval")
    pairs = []
    for p, q in itertools.pairwise(values):
        m = (Fraction(q) - Fraction(p)) * 4000 * SCALE / d
        pairs.append(
            (math.floor(min(m * a, m * (a + 1))), math.ceil(max(m * a, m * (a + 1))))
        )
    return pairs


def exponent(n):
    # Two terminating rational sums from a longer alternating series.
    polynomial = Fraction(1)
    step = Fraction(1)
    for i in range(1, 21):
        step /= -i * n
        polynomial += step
    x = math.floor(EXP * (polynomial - step / (21 * n)))
    y = math.ceil(EXP * polynomial)
    need(0 < x <= y < EXP and y * (n + 1) <= n * EXP, "exponential bound")
    return x, y


def channel(port, factor):
    need(port in PORTS and factor in (1, 10), "grid choice")
    n = 500 * factor
    low, high = exponent(n)
    cells = slopes(port)
    bound = max(max(-a, b) for a, b in cells)
    slack = math.ceil(Fraction(bound, 2 * n * n))
    req = array("q")
    yl = yh = zl = zh = 0
    d = n * EXP
    for i in range(-12_000 * factor, 13_000 * factor):
        j = (i if i >= 0 else -1 - i) // factor
        a, b = cells[j] if j < 8000 else (0, 0)
        # Each row is a convex combination of adjacent states and input.
        ls = min(r * (n * zl + yl) + (d - r * (n + 1)) * a for r in (low, high)) // d
        hs = -(
            (-max(r * (n * zh + yh) + (d - r * (n + 1)) * b for r in (low, high))) // d
        )
        p = 0 if i < -8000 * factor else slack
        req.append(min(zl, ls) - p)
        req.append(max(zh, hs) + p)
        yl = min(r * yl + (EXP - r) * a for r in (low, high)) // EXP
        yh = -((-max(r * yh + (EXP - r) * b for r in (low, high))) // EXP)
        zl, zh = ls, hs
    need(sys.byteorder == "little" and req.itemsize == 8, "binary platform")
    return req.tobytes()


def blocks(fetch):
    base = opus.resolve() if fetch else timegate.labels.rms.NASA
    key = response.U102
    mask = response.scope()[key]
    old = json.loads((HERE / "overlap.json").read_bytes())["records"][key]["blocks"]
    with timegate.staging() as temp:
        _, data, _ = timegate.streams(key, temp, base, fetch)
        need(seal(data) == mask["tab_sha256"] and mask["block_rows"] == N, "corpus")
        output = []
        for idx in ("22", "23", "24"):
            start = 264 + int(idx) * 212 * N
            rows = range(start, start + 212 * N, 212)
            timestamps = [data[i : i + 16] for i in rows]
            values = [data[i + 54 : i + 64] for i in rows]
            need(
                seal(b"".join(values)) == old[idx]["printed_signal"]
                and seal(b"".join(timestamps)) == old[idx]["printed_time"],
                "wrong original columns",
            )
            first = Decimal(timestamps[0].decode("ascii"))
            need(
                all(
                    100 * (Decimal(t.decode("ascii")) - first) == j
                    for j, t in enumerate(timestamps)
                ),
                "irregular camera",
            )
            ratios = [Decimal(v.decode("ascii")).as_integer_ratio() for v in values]
            denom = math.lcm(*(b for a, b in ratios))
            nums = [a * (denom // b) for a, b in ratios]
            divider = reduce(math.gcd, nums)
            need(divider > 0, "unusable scale")
            x = [val // divider for val in nums]
            relative = b"".join(
                struct.pack("<qq", j * 10000, v) for j, v in enumerate(x)
            )
            need(seal(relative) == old[idx]["relative_scaled"], "different noise")
            output.append(struct.pack("<24101q", *x))
    return b"".join(output)


def build(folder):
    exe = folder / "arrivals"
    subprocess.run(
        [
            "c++",
            "-std=c++17",
            "-O3",
            "-Wall",
            "-Wextra",
            "-Werror",
            HERE / "enumerate.cpp",
            "-o",
            exe,
        ],
        check=True,
        timeout=600,
    )
    return exe


def masks():
    tables = [bytearray(256) for _ in range(8)]
    for code in range(256):
        a, b = divmod(code, 16)
        x = a & b
        y = a | b
        flags = (
            x & 1,
            x & 2,
            y & 4,
            y & 8,
            (x & 4 and not y & 2),
            (y & 4 and not x & 2),
        )
        valid = all(
            (not c & 1 or c & 2 and c & 4)
            and (not c & 2 or c & 8)
            and (not c & 4 or c & 8)
            for c in (a, b)
        )
        for tab, v in zip(
            tables,
            (*flags, not (flags[5] or flags[0] or not flags[3]), not valid),
            strict=True,
        ):
            tab[code] = int(bool(v))
    return list(map(bytes, tables))


def inspect(buf, f):
    need(len(buf) == 2 * 940000 * f + 1, "incomplete knots")
    totals = []
    counts = []
    for tab in masks():
        bits = buf.translate(tab)
        totals.append(sum(bits[1::2]) * (250 // f))
        counts.append(bits[0] + bits.count(b"\0\1"))
    need(counts.pop() == totals.pop() == 0, "impossible set bits")
    return [totals[:4], counts[:4], *totals[4:]]


def run(fetch):
    fixed = references()
    signals = blocks(fetch)
    result = {}
    with timegate.staging() as tmp:
        binary = build(tmp)
        for f in (1, 10):
            args = signals + b"".join(channel(name, f) for name in PORTS)
            blob = subprocess.check_output([binary, str(f)], input=args, timeout=2300)
            row_size = 1880000 * f + 1
            need(len(blob) == 6 * row_size, "missing observation")
            cells = {}
            j = 0
            for index in ("22", "23", "24"):
                entry = []
                for method in (3, 4):
                    stats = inspect(blob[j : j + row_size], f)
                    if f == 1:
                        need(
                            stats == fixed["blocks"][index]["coverage"][method][1],
                            "published bounds differ",
                        )
                    entry.append(stats)
                    j += row_size
                cells[index] = entry
            result[str(250 // f)] = {
                "digest": hashlib.sha256(blob).hexdigest(),
                "records": cells,
                "input": seal(args),
                "flag_count": len(blob),
            }
            print("Compared", f, len(blob), "interiors and knots", flush=True)
    obj = {
        "study": STUDY,
        "primary_sha256": RAW,
        "results": result,
        "field_credit": False,
        "decision": "ABSTAIN",
    }
    validate(obj)
    source.expose("direct", obj)


def validate(doc):
    need(
        doc["study"] == STUDY
        and doc["primary_sha256"] == RAW
        and doc["field_credit"] is False
        and doc["decision"] == "ABSTAIN"
        and set(doc["results"]) == {"250", "25"},
        "changed scope",
    )
    original = references()
    for size, row in doc["results"].items():
        n = int(size)
        need(
            row["flag_count"] == 6 * (470000000 // n + 1)
            and set(row["records"]) == set(original["blocks"]),
            "flag count",
        )
        for i, entry in row["records"].items():
            for method, v in zip((3, 4), entry, strict=True):
                if size == "250":
                    need(
                        v == original["blocks"][i]["coverage"][method][1],
                        "different scheduled result",
                    )
                (a, b, c, d), parts, u, m, q = v
                need(
                    len(parts) == 4
                    and 0 <= a <= min(b, c)
                    and max(b, c) <= d <= 235000000
                    and 0 <= u <= m
                    and max(0, c - b) <= m <= min(c - a, d - b)
                    and q >= 0
                    and a + m + q == d
                    and all(z % n == 0 for z in (*v[0], u, m, q)),
                    "counts",
                )

    need(
        seal(source.package(doc))
        == "842093707dd861b24f011d828667dcdac50bc315a1dd521ad18aa1a4bbbac5c3",
        "different independent enumeration",
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--fetch", action="store_true")
    cli.add_argument("--raw", action="store_true")
    opt = cli.parse_args()
    if opt.fetch or opt.raw:
        run(opt.fetch)
    else:
        doc = json.loads((HERE / "direct.json").read_bytes())
        validate(doc)
        for grid in ("250", "25"):
            block = doc["results"][grid]
            for j in (0, 1):
                print(
                    grid,
                    j,
                    list(
                        map(
                            sum,
                            zip(
                                *(
                                    row[j][0] + row[j][2:]
                                    for row in block["records"].values()
                                ),
                                strict=True,
                            ),
                        )
                    ),
                    "ABSTAIN",
                )
