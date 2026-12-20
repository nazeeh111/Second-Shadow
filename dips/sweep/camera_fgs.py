"""Run the local rehearsal check on the two eligible public FGS development blocks."""

import argparse
import json
import math
import struct
import sys
from hashlib import sha256

from dips.forty import telemetry

from . import camera, camera_check
from .source import HERE, need, package, save_or_check

PROTOCOL = "00d4f2dd331bb403f7c9708bab945c27757cc053"


def fixture(values):
    rows = ["mid_us,exposure_us,clock_bound_us,flux,sigma,quality"]
    for i, n in enumerate(values):
        rows.append(f"{12500 + 25000 * i},25000,0,{n},{1 + math.isqrt(n - 1)},ok")
    return ("\n".join(rows) + "\n").encode("ascii")


def exercise(raw):
    need(sha256(raw).hexdigest() == telemetry.DIGEST, "not the registered telemetry")
    data, prior = telemetry.blocks(telemetry.parse(raw), 241)
    size = 9640
    need(
        prior["complete_blocks"] == 9
        and sorted(data) == [2, 6]
        and prior["discarded_samples"] == 2928,
        "block selection",
    )
    records = {}
    for b in range(9):
        sums = []
        faulty = nonpositive = 0
        for offset in range(b * size, (b + 1) * size):
            v = [
                struct.unpack_from(">i", raw, 20160 + 4 * (i * 89_688 + offset))[0]
                for i in range(4)
            ]
            if min(v) < 0 or max(v) > 65535:
                faulty += 1
            total = sum(v)
            nonpositive += int(total <= 0)
            sums.append(total)
        if faulty or nonpositive:
            why = {"out_of_range": faulty, "nonpositive": nonpositive}
            need(b not in data and prior["rejected"][str(b)] == why, "withholding")
            records[str(b)] = {
                "status": "WITHHOLD",
                "reason": why,
                "field_credit": False,
            }
            continue
        need(data[b] == sums, "changed counter values")
        raw_input = fixture(sums)
        result = camera.inspect(raw_input)
        timing = [12500 + 25000 * i for i in range(size)]
        x = [n * 100_000_000 for n in sums]
        signature = camera_check.compare(timing, x, result)
        screen = result["screen"]
        need(
            screen["frames"] == screen["recorded_frames"] == size
            and screen["window_open_half_us_min"] == 482000000
            and screen["max_clock_bound_us"] == 0
            and screen["max_interval_us"] == 25000,
            "time base",
        )
        records[str(b)] = {
            "status": result["status"],
            "field_credit": False,
            "test_csv_sha256": sha256(raw_input).hexdigest(),
            "both_readers_sha256": signature,
            "blank_tags": len(result["blank_tags_us"]),
            "durations_us": {
                key: {
                    k: v
                    for k, v in case.items()
                    if k in {"guaranteed_us", "impossible_us", "undecided_us"}
                }
                for key, case in result["fractions_by_denominator"].items()
            },
        }
    return {
        **camera.GATES,
        "source": telemetry.NAME,
        "public_sha256": telemetry.DIGEST,
        "metadata": "assumed 25 ms spacing and shutter, zero timing error and synthetic count uncertainties",
        "prior_outcomes_known": True,
        "plan": PROTOCOL,
        "blocks": records,
        "unused_tail_samples": 2928,
    }


def main():
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("--save", action="store_true")
    a.add_argument("--fetch", choices=("nasa", "mirror", "github"))
    opts = a.parse_args()
    raw = (
        telemetry.acquire(opts.fetch)
        if opts.fetch
        else telemetry.PHOTOMETRY.read_bytes()
    )
    result = exercise(raw)
    dest = HERE / "camera-fgs.json"
    if opts.save:
        save_or_check(dest, package(result))
    need(dest.read_bytes() == package(result), "different camera replay")
    print(json.dumps(result, indent=2))
    print("Seven withheld. Both readers agree on two development blocks. ABSTAIN.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
