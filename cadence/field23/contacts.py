"""Privately bound midpoint residuals for 111927 only. No observing credit."""

import argparse
import csv
import json
import re
from collections import Counter
from datetime import datetime, timedelta
from fractions import Fraction as F
from pathlib import Path

from field import primary
from regional import bounds as b

from .. import north
from . import check

COLS = primary.COLS.copy()
COLS[3] = "event"
EVENT = "111927"
MICRO = timedelta(microseconds=1)


def reference():
    doc = check.validate()
    north.inputs()
    b.need(
        north.PRINTED == datetime.fromisoformat("2026-12-23T07:15:29.8Z")
        and str(doc["event"]) == EVENT
        and north.LAG == (F(-4, 5), F(0)),
        "date or origin",
    )
    return [offset("2026-12-23T" + s + "Z") for s in doc["recording_utc"]]


def offset(s):
    b.need(
        re.fullmatch(r"2026-12-23T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,6})?Z", s),
        "timestamp",
    )
    return (datetime.fromisoformat(s) - north.PRINTED) // MICRO


def box(lat, lon, height, radius):
    return survey_box(lat, lon, height, radius, (north.LAT, north.LON, north.HEIGHT))


def survey_box(lat, lon, height, radius, domains):
    """Conservative WGS84 chart box containing an entire 3-D survey ball."""
    b.need(all(type(k) in (int, F) for k in (lat, lon, height, radius)), "exact bounds")
    lat, lon, height, radius = map(F, (lat, lon, height, radius))
    b.need(-90 <= lat <= 90 and -180 <= lon <= 180 and radius >= 0, "coordinates")
    # On the closed chart box the inverse WGS84 latitude and longitude
    # gradients are bounded by 1/100000 and 1/70000 degrees per metre.
    # Height has unit gradient. See README for the first-exit argument.
    b.need(
        -45 <= domains[0][0] <= domains[0][1] <= 45 and domains[2][0] >= -100,
        "metric domain",
    )
    pi = b.PI[0]
    b.need(
        1000 * (b.R * (1 - b.E2) - F(1, 10)) * pi / 180 > 100000
        and 1000 * (b.R - F(1, 10)) * F(7, 10) * pi / 180 > 70000
        and 2 * 7**2 < 10**2,
        "metric",
    )
    limits = []
    for center, divisor, domain in zip(
        (lat, lon, height),
        (100000, 70000, 1),
        domains,
        strict=True,
    ):
        interval = (center - radius / divisor, center + radius / divisor)
        if interval[0] < domain[0] or interval[1] > domain[1]:
            return None
        limits.append(interval)
    return tuple(limits)


def analyze(row, reference_us):
    return score_contacts(
        row, reference_us, offset, box, north.enclosure, north.PRINTED
    )


def score_contacts(row, reference_us, stamp, chart, solve, origin):
    b.need(row[15] in ("yes", "no"), "audit state")
    b.need(all(row[4:8]) or not any(row[4:8]), "survey fields")
    a, z, dlo, dhi, rlo, rhi = map(stamp, row[8:14])
    b.need(re.fullmatch("[0-9]{1,12}", row[14]), "clock bound")
    shared = int(row[14])
    b.need(
        a <= dlo - shared and dlo <= dhi < rlo <= rhi and rhi + shared <= z,
        "contact coverage",
    )
    survey = chart(*primary.coordinates(row[4:8])) if row[4] else None
    if row[15] != "yes":
        return "unaudited", None
    if not row[4]:
        return "unsurveyed", None
    if survey is None:
        return "outside", None
    pred = solve(*survey)[-1]
    result = primary.residual((dlo, dhi), (rlo, rhi), shared, pred)
    return "scored", {
        **result,
        "camera": row[0],
        "both_inside_recording": reference_us[0] <= dlo - shared
        and rhi + shared <= reference_us[1],
        "time_origin_utc": origin.isoformat(),
    }


def read(stream, detail=False):
    return inspect_event(stream, detail, EVENT, reference(), analyze)


def inspect_event(stream, detail, identifier, times, interpret):
    src = csv.reader(stream, strict=True)
    b.need(next(src, None) == COLS, "wrong header")
    seen = set()
    status = Counter()
    summary = Counter()
    scores = []
    flags = 0
    for row in src:
        b.need(len(row) == len(COLS), "column count")
        label, first, second, event = row[:4]
        b.need(
            event == identifier
            and re.fullmatch("[A-Za-z0-9][A-Za-z0-9_-]{0,47}", label)
            and label not in seen,
            "camera or event",
        )
        seen.add(label)
        b.need(first in primary.PRIMARY and second in primary.SECONDARY, "state")
        flags += int(second in ("candidate", "ambiguous"))
        status[first] += 1
        if first == "two_edges":
            category, result = interpret(row, times)
            summary[category] += 1
            if result is not None:
                scores.append(result)
        else:
            b.need(not any(row[4:]), "unscored fields")
    review = bool(
        flags
        or status["partial"]
        or status["unclear"]
        or status["two_edges"] > len(scores)
    )
    result = {
        "event": int(identifier),
        "reports": len(seen),
        "primary": {k: status[k] for k in primary.PRIMARY},
        "two_contact_status": {
            k: summary[k] for k in ("scored", "outside", "unsurveyed", "unaudited")
        },
        "directions": dict(Counter(x["direction"] for x in scores)) if scores else None,
        "secondary_flags": flags,
        "review_required": review,
        "action": "REFER FOR INDEPENDENT REDUCTION" if review else "ABSTAIN",
        "field": "ABSTAIN",
        "field_credit": False,
        "exclusions": [],
    }
    if detail:
        result["private_do_not_publish"] = scores
    return result


class Private(argparse.ArgumentParser):
    def error(self, message):
        super().error(
            "Cannot score. Check the private file, event, columns, timing and audit fields. Keep every candidate for independent review."
        )


if __name__ == "__main__":
    cli = Private(
        prog="python3 -B -m cadence.field23.contacts",
        description=__doc__,
        allow_abbrev=False,
    )
    cli.add_argument("file", type=Path)
    cli.add_argument("--private-detail", action="store_true")
    args = cli.parse_args()
    try:
        with args.file.open("rt", newline="", encoding="utf-8-sig") as f:
            result = read(f, args.private_detail)
    except (ValueError, ArithmeticError, OSError, UnicodeError, csv.Error):
        cli.error("private check failed")
    print(json.dumps(result, indent=2, sort_keys=True))
    if result["review_required"]:
        raise SystemExit(2)
