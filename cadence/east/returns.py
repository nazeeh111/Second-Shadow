"""Local checks on one event. Keep timestamps and survey information private."""

import argparse
import csv
import json
import re
from datetime import datetime, timedelta
from pathlib import Path

from field.catalog import require

from .. import north_frames as shutter
from ..field23 import contacts as c
from . import check, check_clock, clock

ZERO = datetime.fromisoformat("2026-12-30T15:54:45Z")
STOP = datetime.fromisoformat("2026-12-30T16:00:15Z")
TAG = b"second-shadow/111934/clock/2026-12-30/v1\0"
STEP = timedelta(microseconds=1)


def stamp(value):
    require(
        re.fullmatch(r"2026-12-30T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,6})?Z", value),
        "wrong UTC",
    )
    return (datetime.fromisoformat(value) - clock.REF) // STEP


def window():
    result = check.validate()
    check_clock.run()
    clock.inputs()
    require(
        result["event"] == 111934
        and result["recording_utc"] == [t.strftime("%H:%M:%S") for t in (ZERO, STOP)]
        and STOP - ZERO == timedelta(seconds=330),
        "wrong time",
    )
    return clock.OUT.read_bytes()


def timing(lines):
    return shutter.read_series(lines, 111934, ZERO, STOP, TAG, window())


def box(lat, lon, h, radius):
    return c.survey_box(lat, lon, h, radius, (clock.LAT, clock.LON, clock.HEIGHT))


def reduce_contacts(row, limits):
    return c.score_contacts(row, limits, stamp, box, clock.enclosure, clock.REF)


def contacts(stream, detail=False):
    window()
    limits = [(t - clock.REF) // STEP for t in (ZERO, STOP)]
    return c.inspect_event(stream, detail, "111934", limits, reduce_contacts)


class Local(argparse.ArgumentParser):
    def error(self, message):
        super().error(
            "Check the local input, registered date, header, timing and survey. Keep candidates for review and all reports private."
        )


if __name__ == "__main__":
    cli = Local(
        prog="python3 -B -m cadence.east.returns",
        description=__doc__,
        allow_abbrev=False,
    )
    cli.add_argument("kind", choices=("timing", "contacts"))
    cli.add_argument("local", type=Path)
    cli.add_argument("--private-detail", action="store_true")
    args = cli.parse_args()
    if args.kind == "timing" and args.private_detail:
        cli.error("unsupported")
    try:
        if args.kind == "timing":
            with args.local.open("rb") as data:
                report = timing(data)
            review = not report["passes_timing_only"]
        else:
            with args.local.open("rt", newline="", encoding="utf-8-sig") as data:
                report = contacts(data, args.private_detail)
            review = report["review_required"]
    except (OSError, ArithmeticError, csv.Error, ValueError, UnicodeError):
        cli.error("input")
    print(json.dumps(report, indent=2, sort_keys=True))
    if review:
        raise SystemExit(2)
