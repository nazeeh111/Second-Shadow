"""Check a complete paired-dip response file without importing the simulator or detector."""

import argparse
import base64
import hashlib
import json
import math
import random
import struct
import sys
import zlib
from functools import lru_cache
from itertools import product
from pathlib import Path

HERE = Path(__file__).resolve().parent
REGISTRATION = "c435922b0c993a4dd3b950e85bcb1bc8e9a51f7d"
RUN = 50019879835
DIGEST = "f6a09b144d7b53bb748a907d47f18f5d4b98c7d1fbf738a483e332584824ec0f"
INPUTS = {
    "plan.md": "ddc3af8a43945a3d088c6c0d94c9be5dc9b3db2ab48364bc03b0ddd8b658d379",
    "boxes.c": "a13b5dd8ad03c0a887f50271bebe4340b5e4b0fc110a4670defa0dad27b97564",
    "peaks.py": "4888f81690d429b0d8d6aff9d4893fab80d6b18a48ee535e8fe51a2d66fbe132",
    "motion.py": "44e086a852680e46b36abfac2186a56ee7670c5a6fbc2d501b53694f1ae2f990",
    "measure.py": "0d015a0cd93287aea1ec043ba32145c671cec5836fc663bd962bb5ba3149af1c",
}
T = 25000
N = 1024
COUNT = 92162
SIZES = {3, 6, 9, 12, 24, 48, 72, 88, 104}
GAPS = (
    -300000,
    -100000,
    0,
    12500,
    25000,
    37500,
    50000,
    100000,
    250000,
    1000000,
    4000000,
)
BODIES = (round(19.7e6 / 14.5), round(math.sqrt(2.15**2 - 1) * 1e6 / 14.5))
PPM = 10**6


def need(ok, message):
    if not ok:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def decode(encoded):
    """Accept only one complete, bounded little-endian disclosure."""
    need(
        0 < len(encoded) < 2_000_000 and encoded.endswith(b"\n"), "file size or newline"
    )
    compressed = base64.b64decode(encoded[:-1], validate=True)
    need(base64.b64encode(compressed) == encoded[:-1], "noncanonical base64")
    reader = zlib.decompressobj()
    rows = reader.decompress(compressed, COUNT * 12 + 1)
    need(
        reader.eof
        and not reader.unused_data
        and not reader.unconsumed_tail
        and len(rows) == COUNT * 12,
        "truncated, surplus or incomplete rows",
    )
    need(digest(rows) == DIGEST, "different response stream from registered run")
    return list(struct.iter_unpack("<hhhhhh", rows))


def at_most(u, wins, n, cells):
    """Exact comparison P_{u/10^6}(X >= wins) <= .05/cells.

    Accumulate binomial weights downwards from n successes. Stop as soon
    as the threshold is crossed. No tail approximation enters a bound.
    """
    if u == 0:
        return wins > 0
    if u == PPM:
        return False
    target = PPM**n
    mass = u**n * 20 * cells
    for j in range(n, wins - 1, -1):
        target -= mass
        if target < 0:
            return False
        if j > wins:
            mass = mass * j * (PPM - u) // (u * (n - j + 1))
    return True


@lru_cache(None)
def lower(wins, n=N, cells=90):
    need(
        all(type(k) is int for k in (wins, n, cells))
        and 0 <= wins <= n
        and n > 0
        and cells >= 1,
        "invalid counts",
    )
    if not wins:
        return 0
    left, right = 0, PPM
    while right - left > 1:
        mid = (right + left) // 2
        if at_most(mid, wins, n, cells):
            left = mid
        else:
            right = mid
    return left


def draws():
    need(sys.version_info[:2] == (3, 14), "use the registered Python 3.14 placements")
    g = random.Random(39620261217)
    return [
        (2 + 4 * g.randrange(2), 10_000_000 + g.randrange(221_000_000))
        for _ in range(N)
    ]


def geometry(primary, side, gap):
    h, r = BODIES
    nearest = primary + side * h
    satellite = nearest + side * (gap + r)
    start = nearest if side > 0 else nearest - gap
    return satellite, start, start + gap


def has_shutter(left, right):
    """A full exposure begins halfway between consecutive midpoints."""
    delay = (T // 2 - left) % T
    return left + delay + T <= right


def limits(gap):
    discrete = min(T, max(0, gap - T + 1))
    for side in (-1, 1):
        count = 0
        for p in range(T):
            _, left, right = geometry(p, side, gap)
            first = (left + T // 2 + T - 1) // T
            count += (2 * first + 1) * T <= 2 * right
        need(count == discrete, "gap ceiling disagrees with enumeration")
    continuous = min(T, max(0, gap - T))
    return {
        "gap_us": gap,
        "integer_ppm": PPM * discrete // T,
        "continuous_ppm": PPM * continuous // T,
    }


def inspect(row, gap=None):
    """Validate supports and times. Only a raw replay can check the flux cut."""
    a, b, c, d, w, h = row
    result = []
    for x, y in [(a, b), (c, d)]:
        if (x, y) == (-1, -1):
            continue
        need(0 <= x < y <= 9640 and y - x in SIZES, "invalid detector support")
        result.append((x + y - 1) * T)  # twice the center in microseconds
    if len(result) < 2:
        need(c == d == w == h == -1, "secondary or witness without two candidates")
    else:
        need(
            (b <= c or d <= a) and abs(result[1] - result[0]) >= 600000,
            "overlapping or close peaks",
        )
        lo, hi = min(b, d), max(a, c)
        need(w == -1 or lo <= w < hi, "quiet sample outside fitted gap")
        need(h == -1 or gap is not None and 0 <= w <= h < hi, "impossible full witness")
        if w >= 0 and gap is not None:

            def clear(i):
                return gap[0] <= i * T - T // 2 and i * T + T // 2 <= gap[1]

            need(h == -1 or clear(h), "exposure crosses a contact")
            need(not clear(w) or h == w, "skipped first clear witness")
    return result


def near(x, truth):
    return abs(x - 2 * truth) <= 200000


def paired(times, primary, moon):
    return len(times) == 2 and (
        near(times[0], primary)
        and near(times[1], moon)
        or near(times[1], primary)
        and near(times[0], moon)
    )


def cell(rows, controls, placements, model, denominator, side, gap):
    names = (
        "eligible",
        "no_alarm",
        "first_primary",
        "first_moon",
        "review",
        "joint",
        "joint_quiet",
        "joint_clear",
        "control_joint",
        "vetoed",
        "scored",
    )
    counts = dict.fromkeys(names, 0)
    for row, (control, reference), (_, p) in zip(
        rows, controls, placements, strict=True
    ):
        m, l, r = geometry(p, side, gap)
        peaks = inspect(row, (l, r))
        if model == "geometric" and gap == -300000:
            need(
                row == control,
                "fully nested geometric trial differs from primary alone",
            )
        eligible = has_shutter(l, r)
        joint = paired(peaks, p, m)
        blank = paired(reference, p, m)
        clear = joint and row[5] >= 0
        counts["eligible"] += eligible
        counts["no_alarm"] += not peaks
        counts["first_primary"] += bool(peaks) and near(peaks[0], p)
        counts["first_moon"] += bool(peaks) and near(peaks[0], m)
        counts["review"] += row[4] >= 0
        counts["joint"] += joint
        counts["joint_quiet"] += joint and row[4] >= 0
        counts["joint_clear"] += clear
        counts["control_joint"] += blank
        counts["vetoed"] += clear and blank
        counts["scored"] += clear and not blank
    need(
        counts["scored"]
        <= counts["joint_clear"]
        <= min(counts["joint_quiet"], counts["eligible"]),
        "inconsistent subset",
    )
    return dict(
        model=model,
        denominator=denominator,
        order="before" if side < 0 else "after",
        gap_us=gap,
        **counts,
        lower_ppm=lower(counts["scored"]),
    )


def report(encoded):
    for f, h in INPUTS.items():
        need(digest((HERE / f).read_bytes()) == h, "changed registration " + f)
    rows = decode(encoded)
    need(BODIES == (1358621, 131261), "chord lengths")
    placement = draws()
    blanks = []
    for b, row in zip((2, 6), rows[:2], strict=True):
        peaks = inspect(row)
        blanks.append(
            {
                "block": b,
                "alarms": len(peaks),
                "review": row[4] >= 0,
                "draws": sum(k == b for k, _ in placement),
            }
        )
    controls = {}
    baseline = []
    cursor = 2
    for q in (1, 2):
        group = rows[cursor : cursor + N]
        cursor += N
        controls[q] = [(row, inspect(row)) for row in group]
        review = sum(row[4] >= 0 for row in group)
        baseline.append(
            {
                "denominator": q,
                "review": review,
                "upper_ppm": PPM - lower(N - review),
                "alarms": sum(row[0] >= 0 for row in group),
                "pairs": sum(row[2] >= 0 for row in group),
            }
        )
    outcomes = []
    for shape, q, s, g in product(("geometric", "optical"), (1, 2), (-1, 1), GAPS):
        outcomes.append(
            cell(rows[cursor : cursor + N], controls[q], placement, shape, q, s, g)
        )
        cursor += N
    need(cursor == COUNT and len(outcomes) == 88, "cell count")
    return {
        "registration": REGISTRATION,
        "run": RUN,
        "decoded_sha256": DIGEST,
        "records": COUNT,
        "scope": "development only",
        "field_credit": False,
        "draws_per_cell": N,
        "simultaneous_cells": 90,
        "unaltered": blanks,
        "primary_only": baseline,
        "phase": [limits(g) for g in GAPS],
        "cells": outcomes,
    }


def render(value):
    return (json.dumps(value, indent=2, sort_keys=True) + "\n").encode()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--from-file", type=Path, help="read responses here and emit report to stdout"
    )
    opts = p.parse_args()
    source = opts.from_file or HERE / "positions.b64"
    encoded = render(report(source.read_bytes()))
    if opts.from_file:
        sys.stdout.buffer.write(encoded)
    else:
        need(
            encoded == (HERE / "results.json").read_bytes(),
            "saved report differs from recomputation",
        )
        print(
            "92,162 records, 88 paired settings, two control rates and 90 exact bounds verified."
        )
        print("Development replay only. No coverage credit or field exclusion.")


if __name__ == "__main__":
    main()
