"""Every placement with full pre-contact, in-event and post-contact exposures."""

import argparse
import json
from hashlib import sha256
from io import BytesIO
from pathlib import Path

from dips.forty import telemetry
from field import frames
from field.clock import compare

from . import reconcile, returns

HERE = Path(__file__).resolve().parent
RESULT = HERE / "support.json"
PLAN = "800fe985097e5e0cd4211d6efc38a9c7e2c2efc9fcbdb800215b44f3e6da6185"
LENGTH = 330_000_000
HALF = 7_500
POINT = 144_107_500
DURATIONS = (2_000_000, 50_000, 100_000)


def merge(intervals):
    parts = []
    for a, b in sorted(intervals):
        if a > b:
            continue
        if parts and a <= parts[-1][1]:
            parts[-1][1] = max(parts[-1][1], b)
        else:
            parts.append([a, b])
    return parts


def spans(items, length, duration, half, shared):
    """Inputs in us. Return the closed union in half-us ticks relative to start."""
    if not (0 <= shared and 0 <= 2 * half < duration < length):
        raise ValueError("interval assumptions")
    ranges = []
    chain = []
    prior = None
    previous = None

    def finish():
        if len(chain) >= 3:
            first_high = chain[0][1]
            last_low = chain[-1][0]
            for a, b in chain[1:-1]:
                left = max(first_high, b - 2 * duration) + 2 * half
                right = min(last_low - 2 * duration, a) - 2 * half
                if left <= right:
                    ranges.append([left, right])
        chain.clear()

    for x in items:
        if x is not None:
            if x.shared > shared or (
                prior
                and (
                    x.seq <= prior.seq or x.mid <= prior.mid or x.shared != prior.shared
                )
            ):
                raise ValueError("clock or ordering conflict")
            prior = x
        if x is None or x.error > 5000 or not 20000 <= x.lo <= x.hi <= 25000:
            finish()
            previous = None
            continue
        a = 2 * (x.mid - x.residual) - x.hi
        b = 2 * (x.mid + x.residual) + x.hi
        if a < 2 * shared or b > 2 * (length - shared):
            finish()
            previous = None
            continue
        if previous is not None and frames.pair(previous, x)[1]:
            finish()
        previous = x
        chain.append((a, b))
    finish()
    return merge(ranges)


def metrics(union, duration):
    end = 2 * (LENGTH - duration)
    covered = sum(b - a for a, b in union)
    holes = [
        c - b for (_, b), (c, _) in zip([[0, 0], *union], [*union, [end, end]]) if c > b
    ]
    if covered + sum(holes) != end:
        raise ValueError("length accounting")
    serial = json.dumps(union, separators=(",", ":")).encode("ascii")
    return {
        "duration_us": duration,
        "supported_us2": covered,
        "domain_us2": end,
        "unsupported_components": len(holes),
        "widest_unsupported_us2": max(holes, default=0),
        "reference_included": any(a <= 2 * POINT <= b for a, b in union),
        "union_sha256": sha256(serial).hexdigest(),
    }


def collect():
    if sha256((HERE / "reconcile-plan.md").read_bytes()).hexdigest() != PLAN:
        raise ValueError("registered question")
    data = telemetry.parse(telemetry.acquire(None))
    cases = list(compare.telemetry_example("east", data))
    if [name for name, _, _ in cases] != list("012345"):
        raise ValueError("expected six FGS flag blocks")
    base = compare.text("east", exposure=25000, shared=0, offset=12500, count=13200)
    earlier = json.loads((compare.HERE / "public-flags-later.json").read_bytes())
    if earlier["counter_sha256"] != telemetry.DIGEST:
        raise ValueError("different archival input")
    entries = []
    public = returns.window()
    for label, raw, _ in [("all_good", base, None), *cases]:
        receipt = returns.shutter.read_series(
            BytesIO(raw), 111934, returns.ZERO, returns.STOP, returns.TAG, public
        )
        full = receipt["passes_timing_only"]
        if label != "all_good" and full != (
            earlier["east"]["outcomes"][label] == "pass"
        ):
            raise ValueError("different archived quality decision")
        iterator = reconcile.rows(raw)
        if next(iterator) != frames.COLUMNS:
            raise ValueError("timing headers")
        seq = [
            frames.parse(row[1:-1], returns.ZERO) if row[-1] == "ok" else None
            for row in iterator
        ]
        if len(seq) != 13200:
            raise ValueError("clock length")
        scores = []
        for duration in DURATIONS:
            union = spans(seq, LENGTH, duration, HALF, 0)
            record = metrics(union, duration)
            d, r = POINT, POINT + duration
            contact = (0, LENGTH, d - HALF, d + HALF, r - HALF, r + HALF, 0)
            if (reconcile.support(seq, contact) == "bracketed") != record[
                "reference_included"
            ]:
                raise ValueError("reference placement disagreement")
            scores.append(record)
        entries.append(
            {
                "label": label,
                "full_timing": full,
                "unqualified": seq.count(None),
                "placements": scores,
            }
        )
    return {
        "event_clock": 111934,
        "source_sha256": telemetry.DIGEST,
        "plan_sha256": PLAN,
        "clock": "synthetic",
        "primary": "synthetic",
        "observations": 0,
        "span_us": LENGTH,
        "half_width_us": HALF,
        "reference_us": POINT,
        "field_credit": False,
        "field": "ABSTAIN",
        "exclusions": [],
        "segments": entries,
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--record", action="store_true")
    options = ap.parse_args()
    result = collect()
    raw = (json.dumps(result, sort_keys=True, indent=2) + "\n").encode()
    if options.record:
        with RESULT.open("xb") as f:
            f.write(raw)
    if RESULT.read_bytes() != raw:
        raise ValueError("different primary support")
    for case in result["segments"]:
        print(
            case["label"],
            case["full_timing"],
            case["unqualified"],
            [
                (
                    v["duration_us"],
                    v["supported_us2"],
                    v["unsupported_components"],
                    v["widest_unsupported_us2"],
                    v["reference_included"],
                )
                for v in case["placements"]
            ],
        )
    print("Bounded synthetic contacts only. ABSTAIN.", sha256(raw).hexdigest())


if __name__ == "__main__":
    main()
