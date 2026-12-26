"""Check the public Eastern prediction and request one geocentric ephemeris."""

import argparse
import hashlib
import json
from pathlib import Path

from track import source as s

from . import sources, stellar

PLAN = "d65c538654e916672530b4e1d2b549b76ae1c1fc0a28557e072bc562be5ee01d"
REVISION = "f23ffaf880c6bad1695fc3afd63fa26a581027d6"


def check_plan():
    plan = sources.HOME / "ephemeris-plan.md"
    s.require(hashlib.sha256(plan.read_bytes()).hexdigest() == PLAN, "plan changed")
    s.require(sources.inputs()[0]["star"] == sources.STAR, "unknown sightline")


def previous(doc):
    s.require(doc["orbit"] == "JPL79" and doc["earth"] == "DE441", "review new orbit")


def collect(path, fetch=False):
    check_plan()
    if fetch:
        s.require(not path.exists(), "choose a new private destination")
        chart = sources.forecast_page()
        s.require(chart == stellar.CHART, "check the current chart before continuing")
        print("Chart30", json.dumps(chart, sort_keys=True), flush=True)
        s.fetch(path, east=True)
    result = s.read(path.read_bytes(), east=True)
    # Preserve the returned solution even if a newer one stops the comparison.
    print(
        "Orbit30",
        json.dumps(result, sort_keys=True, separators=(",", ":")),
        flush=True,
    )
    previous(result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path)
    parser.add_argument("--fetch", action="store_true")
    args = parser.parse_args()
    collect(args.path, args.fetch)
