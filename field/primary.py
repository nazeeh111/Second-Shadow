"""Local primary timing comparison with no station data in the default output."""

import argparse
import csv
import json
import re
from collections import Counter
from datetime import datetime, timedelta
from fractions import Fraction as F
from hashlib import sha256
from math import ceil, floor
from pathlib import Path

from regional import bounds as b

from . import crossing as x

HERE = Path(__file__).resolve().parent
PLAN = "e3ad95efc8650eb5618007664d3d7a5a81650b64172cf1b0dad54627e73625d7"
FORECAST = "80bdd37c1412cdd5c9ddeadc9e76a72439a3ade0d31321a21e384817781850f7"
REGION = "ec1ee3bedd3fbf2bcc4e9db06a6da17f429d6526e769784d7e3caedfcd9b71e8"
COLS = [
    "camera",
    "primary",
    "secondary",
    "window",
    "lat_N",
    "lon_E",
    "height_m",
    "survey_m",
    "usable_start_utc",
    "usable_end_utc",
    "D_min_utc",
    "D_max_utc",
    "R_min_utc",
    "R_max_utc",
    "shared_us",
    "audited",
]
PRIMARY = ("two_edges", "partial", "no_primary", "unclear", "loss", "missing")
SECONDARY = ("unassessed", "no_candidate", "candidate", "ambiguous")
MICROSECOND = timedelta(microseconds=1)


def reference():
    def pinned(p, expected):
        data = p.read_bytes()
        b.need(sha256(data).hexdigest() == expected, "changed preregistration")
        return data

    pinned(HERE / "primary-plan.md", PLAN)
    b.verify_chart()
    main = json.loads(pinned(b.ROOT / "forecast.json", FORECAST))
    region = json.loads(pinned(b.ROOT / "regional/window.json", REGION))
    b.need(datetime.fromisoformat(main["event_utc"]) == b.CA, "wrong date")
    return {
        k: tuple((datetime.fromisoformat(v) - b.CA) // MICROSECOND for v in values)
        for k, values in (("DE", main["record_utc"]), ("US", region["recording_utc"]))
    }


def offset(value):
    b.need(
        re.fullmatch(r"2026-12-21T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,6})?Z", value),
        "UTC timestamp",
    )
    return (datetime.fromisoformat(value) - b.CA) // MICROSECOND


def coordinates(words):
    b.need(
        all(re.fullmatch(r"-?[0-9]{1,6}(?:\.[0-9]{1,12})?", v) for v in words),
        "decimal values",
    )
    return tuple(map(F, words))


def residual(d, r, common, forecast_us):
    """Compute outward integer microseconds. Offset enters the sum and cancels in R-D."""
    b.need(d[0] <= d[1] < r[0] <= r[1] and common >= 0, "contact order")
    a = F(d[0] + r[0], 2) - common
    c = F(d[1] + r[1], 2) + common
    lo, hi = forecast_us
    b.need(lo <= hi, "prediction order")
    error = floor(a - hi), ceil(c - lo)
    return {
        "predicted_us_CA": (lo, hi),
        "midpoint_us_CA": (floor(a), ceil(c)),
        "duration_us": (r[0] - d[1], r[1] - d[0]),
        "residual_us": error,
        "direction": "later"
        if error[0] > 0
        else "earlier"
        if error[1] < 0
        else "includes_zero",
    }


def analyze(row, window):
    b.need(row[-1] == "yes", "independent audit required")
    where = coordinates(row[4:8])
    a, z, d1, d2, r1, r2 = map(offset, row[8:14])
    b.need(re.fullmatch(r"[0-9]{1,12}", row[14]), "clock bound")
    c = int(row[14])
    b.need(a <= d1 - c and r2 + c <= z, "usable span")
    t = x.outward(x.enclose(*where))
    score = residual((d1, d2), (r1, r2), c, t)
    return {
        "camera": row[0],
        **score,
        "overlaps_nominal_window": a < window[1] and window[0] < z,
        "both_within_nominal_window": window[0] <= d1 - c and r2 + c <= window[1],
    }


def read(stream, detail=False):
    windows = reference()
    rows = csv.reader(stream, strict=True)
    b.need(next(rows, None) == COLS, "header")
    seen = set()
    scores = []
    status = Counter()
    flagged = 0
    for row in rows:
        b.need(len(row) == len(COLS), "column count")
        name, outcome, other, region = row[:4]
        b.need(
            re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,47}", name) and name not in seen,
            "camera",
        )
        seen.add(name)
        b.need(outcome in PRIMARY and other in SECONDARY and region in windows, "state")
        status[outcome] += 1
        flagged += int(other in ("candidate", "ambiguous"))
        if outcome == "two_edges":
            scores.append(analyze(row, windows[region]))
        else:
            b.need(not any(row[4:]), "unscored row")
    referral = flagged > 0 or status["unclear"] > 0 or status["partial"] > 0
    answer = {
        "field": "ABSTAIN",
        "field_credit": False,
        "purpose": "primary timing only",
        "reported": len(seen),
        "primary": {k: status[k] for k in PRIMARY},
        "secondary_flags": flagged,
        "review_required": referral,
        "action": "REFER FOR INDEPENDENT REDUCTION" if referral else "ABSTAIN",
        "scored": len(scores),
        "timing_summary": dict(Counter(s["direction"] for s in scores))
        if scores
        else None,
    }
    if detail:
        answer["private_do_not_publish"] = scores
    return answer


class PrivateParser(argparse.ArgumentParser):
    def error(self, message):
        # Even a split path, unexpected extra file or unknown option can carry a name.
        super().error(
            "Cannot score. Check the command, quoted path, file format, contact brackets, survey, audit and reference pins. Preserve all flagged signals for independent reduction."
        )


def main():
    cli = PrivateParser(
        prog="python3 -m field.primary", description=__doc__, allow_abbrev=False
    )
    cli.add_argument("file", type=Path)
    cli.add_argument(
        "--private-detail",
        action="store_true",
        help="include sensitive per-camera timing on a private terminal",
    )
    args = cli.parse_args()
    try:
        with args.file.open(encoding="utf-8-sig", newline="") as stream:
            answer = read(stream, args.private_detail)
    except (ValueError, ArithmeticError, OSError, csv.Error):
        cli.error("invalid return")
    print(json.dumps(answer, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
