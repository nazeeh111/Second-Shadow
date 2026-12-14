"""Recompute the reference-ray table via ERFA with no external observing data."""

import argparse
import subprocess
from datetime import datetime
from math import ceil, degrees, floor
from pathlib import Path

from . import visibility as v
from .check import need


def run(exe):
    rows = v.read()
    events = v.elements()
    times = list(events)
    text = "".join(
        f"{times.index(row['event'])} {row['lat_N']} {row['lon_E']} 9999\n"
        for row in rows
    )
    transfer = v.fixed_times()
    text += "".join(
        f"{times.index(date)} {lat} {lon} {t if date == 'gm21' else 9999}\n"
        for date, lat, lon, t, *_ in transfer
    )
    response = subprocess.run(
        [str(exe.resolve())], input=text, stdout=subprocess.PIPE, check=True, text=True
    )
    maximum = [0.0] * 5
    disagreements = []
    need(
        len(rows) == 1139 and len(response.stdout.splitlines()) == len(rows) + 112,
        "record count",
    )
    for i, (row, record) in enumerate(
        zip(rows, response.stdout.splitlines()[: len(rows)], strict=True)
    ):
        index, t, b, star, sun, ra, dec, _ = map(float, record.split())
        need(
            index == i and row["field"] == "ABSTAIN" and row["deployment"] == "NONE",
            "row identity",
        )
        event = events[row["event"]]
        delta = (
            datetime.fromisoformat(row["geometric_utc"]) - event.epoch
        ).total_seconds()
        # Compare sampled extrema after stripping the analytic change allowance.
        bounds = [
            abs(t - delta),
            abs(b - float(row["offset_km"])),
            abs(star - 0.0215 - float(row["star_floor_deg"])),
            abs(sun + 0.0215 - float(row["sun_ceiling_deg"])),
            degrees(max(abs(ra - event.ra), abs(dec - event.dec))) * 3600,
        ]
        maximum = list(map(max, maximum, bounds))
        low = floor((star - 0.0215) * 1000) / 1000
        high = ceil((sun + 0.0215) * 1000) / 1000
        for label, h, d in (("dark30", 30, -18), ("twilight20", 20, -12)):
            approved = low >= h + 0.1 and high <= d - 0.1
            if (row[label] == "pass") != approved:
                disagreements.append((index, row["event"], row["lon_E"], label))
    for j, (coords, line) in enumerate(
        zip(transfer, response.stdout.splitlines()[len(rows) :], strict=True)
    ):
        date, _, _, _, offset, lo, hi, maxa = coords
        index, _, cross, star, sun, _, _, upper = map(float, line.split())
        need(
            index == len(rows) + j
            and abs(cross - offset) < 1
            and max(abs(star - lo), abs(sun - hi), abs(upper - maxa)) < 0.05,
            "reused point mismatch",
        )
        if date == "gm21":
            need(
                min(lo, star) - 0.0215 > 60 and max(hi, sun) + 0.0215 < -58.9,
                "fixed packet conditions",
            )
        else:
            need(
                min(abs(cross), abs(offset)) > 2616 and max(upper, maxa) + 0.0215 < 6.2,
                "December 23 recheck",
            )
    print("All 56 simulation positions checked again on both December 21 and 23.")
    print(
        "Maximum absolute differences (s, km, deg, deg, arcsec)",
        *(f"{x:.9f}" for x in maximum),
    )
    print("Different screens", disagreements)
    need(
        all(
            x < limit for x, limit in zip(maximum, [0.2, 1, 0.05, 0.05, 2], strict=True)
        ),
        "outside cross-check limits",
    )
    need(
        not disagreements,
        "independent screen disagrees, withhold the disputed meridians",
    )
    print("PASS 1,139 intersections and 2,278 altitude screens. Field ABSTAIN.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("exe", type=Path)
    run(parser.parse_args().exe)
