"""Recheck every synthetic timing placement with an independent, fixed-clock sweep."""

import json
import struct
from hashlib import sha256
from itertools import accumulate
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
FITS = "1aa50edcfb6aff799098cc809acb25906be0d9b47a01ef86392074fcac4f96d6"
PLAN = "800fe985097e5e0cd4211d6efc38a9c7e2c2efc9fcbdb800215b44f3e6da6185"
STEP = 25_000
N = 13_200
E = 7_500
REF = 144_107_500


def require(test):
    if not test:
        raise ValueError("unsupported counter data, calculation or conclusion")


def read():
    data = (ROOT / ".work/fgs/candidate.fits").read_bytes()
    require(len(data) == 2540160 and sha256(data).hexdigest() == FITS)
    # The hash fixes the header, data offset, channel length and byte order.
    streams = [
        struct.iter_unpack(
            ">i", data[20160 + i * 89688 * 4 : 20160 + (i + 1) * 89688 * 4]
        )
        for i in range(4)
    ]
    invalid = []
    for group in zip(*streams, strict=True):
        values = [r[0] for r in group]
        invalid.append(int(min(values) < 0 or max(values) >= 65536 or not any(values)))
    require(len(invalid) == 89688)
    yield "all_good", [0] * N
    for j in range(6):
        yield str(j), invalid[j * N : (j + 1) * N]


def fits(twice, duration, bad):
    """Choose the closest full exposures on both sides and the first inside."""
    low = (twice - 2 * E) // (2 * STEP) - 1
    middle = -(-(twice + 2 * E) // (2 * STEP))
    high = -(-(twice + 2 * duration + 2 * E) // (2 * STEP))
    if not 0 <= low < middle < high < N:
        return False
    return (
        2 * STEP * (middle + 1) <= twice + 2 * duration - 2 * E
        and bad[high + 1] == bad[low]
    )


def intervals(duration, bad):
    """All cut locations are in whole us. Also check each open cell."""
    stop = STEP * N - duration
    cuts = {0, stop}
    for j in range(N + 1):
        for delta in (E, -E, E - duration, -E - duration):
            x = j * STEP + delta
            if 0 < x < stop:
                cuts.add(x)
    points = sorted(cuts)
    pieces = []
    gap_lengths = []
    length = 0
    last = 0
    active = None
    for j, x in enumerate(points):
        exact = fits(2 * x, duration, bad)
        right = j + 1 < len(points) and fits(x + points[j + 1], duration, bad)
        if exact:
            if active is None:
                active = x
                if x > last:
                    gap_lengths.append(x - last)
            if right:
                length += points[j + 1] - x
            else:
                pieces.append([2 * active, 2 * x])
                last, active = x, None
        else:
            require(active is None and not right)
    if stop > last:
        gap_lengths.append(stop - last)
    require(length + sum(gap_lengths) == stop)
    return {
        "duration_us": duration,
        "supported_us2": 2 * length,
        "domain_us2": 2 * stop,
        "unsupported_components": len(gap_lengths),
        "widest_unsupported_us2": 2 * max(gap_lengths, default=0),
        "reference_included": fits(2 * REF, duration, bad),
        "union_sha256": sha256(
            json.dumps(pieces, separators=(",", ":")).encode()
        ).hexdigest(),
    }


def verify(record):
    require(sha256((HERE / "reconcile-plan.md").read_bytes()).hexdigest() == PLAN)
    entries = []
    for label, flags in read():
        cumulative = list(accumulate(flags, initial=0))
        entries.append(
            {
                "label": label,
                "full_timing": sum(flags) == 0,
                "unqualified": sum(flags),
                "placements": [
                    intervals(d, cumulative) for d in (2000000, 50000, 100000)
                ],
            }
        )
    expected = {
        "event_clock": 111934,
        "source_sha256": FITS,
        "plan_sha256": PLAN,
        "clock": "synthetic",
        "primary": "synthetic",
        "observations": 0,
        "span_us": N * STEP,
        "half_width_us": E,
        "reference_us": REF,
        "field_credit": False,
        "field": "ABSTAIN",
        "exclusions": [],
        "segments": entries,
    }
    require(record == (json.dumps(expected, indent=2, sort_keys=True) + "\n").encode())


if __name__ == "__main__":
    verify((HERE / "support.json").read_bytes())
    print(
        "Rebuilt 21 complete placement unions from the four archived FGS counter arrays. ABSTAIN."
    )
