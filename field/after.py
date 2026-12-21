"""Replay the first public return check for Aeolia 111926.

This historical receipt refers only to the two exact public templates. It
cannot ingest private reports, certify an observer or reduce a light curve.
"""

import io
import json
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path

import planner
from comparison import selective

from . import primary

ROOT = Path(__file__).resolve().parents[1]
WHEN = "2026-12-21T00:46:52Z"
PIN = "1a3538be48ef772b6478c7b09260349b41d78ec1"
PINS = {
    "forecast.json": primary.FORECAST,
    "regional/window.json": primary.REGION,
    "coverage.csv": "39b8ddc68be34e16e8bfc82afc0cb217715780f521e5603a6682488f24b8231e",
    "field/primary.csv": "8d1d15d510de92de2cb88f827bd66cc78b53efa52e4c46aff8a638bdcc2cdc4c",
    "actual.json": "eff62bd9f13c206e2462f1961446012a0d4f53110d63aae7002e034055133ac8",
}


def require(ok):
    if not ok:
        raise ValueError(
            "Historical check failed. Keep new reports private and use the return readers."
        )


def pinned(path, expected):
    require(path.is_file() and not path.is_symlink())
    data = path.read_bytes()
    require(sha256(data).hexdigest() == expected)
    return data.decode("ascii")


def timing(stamp, windows):
    t = datetime.fromisoformat(stamp)
    require(stamp.endswith("Z") and t.tzinfo is timezone.utc)
    previous = None
    result = {}
    for kind in ("DE", "US"):
        begin, end = map(datetime.fromisoformat, windows[kind])
        require(begin.tzinfo is timezone.utc and end.tzinfo is timezone.utc)
        require(begin < end < t and (previous is None or previous < begin))
        result[kind] = [v.strftime("%Y-%m-%dT%H:%M:%SZ") for v in (begin, end)]
        previous = end
    return result


def replay():
    src = {name: pinned(ROOT / name, pin) for name, pin in PINS.items()}
    event = json.loads(src["forecast.json"])
    windows = timing(
        WHEN,
        {
            "DE": event["record_utc"],
            "US": json.loads(src["regional/window.json"])["recording_utc"],
        },
    )
    result = planner.review_stream(io.StringIO(src["coverage.csv"]))
    residuals = primary.read(io.StringIO(src["field/primary.csv"]))
    selective_result = selective.returns(ROOT / "coverage.csv")
    summary = {k: result[k] for k in ("action", "field", "conditional_bound", "reason")}
    summary.update(
        usable_count=len(result["usable_offsets"]),
        veto_count=len(result["vetoes"]),
        gap_count=len(result["conditional_uncovered"]),
    )
    require(summary == json.loads(src["actual.json"]))
    require(
        result["station_checks"] == []
        and not residuals["reported"]
        and not residuals["scored"]
        and residuals["timing_summary"] is None
        and not residuals["field_credit"]
        and selective_result["minimum_simultaneous_coverage"] == 0
        and selective_result["hypothetical_upper_percent"] == {"1": 100, "2": 100}
        and summary["conditional_bound"] == 1
        and summary["gap_count"] == 2
        and summary["action"] == event["decision_if_all_usable_null"] == "ABSTAIN"
    )
    return {
        "event": event["id"],
        "as_of_utc": WHEN,
        "record_utc": windows,
        "inputs_at": PIN,
        "sha256": PINS,
        "scope": "Only the supplied public forms. Observation elsewhere is unknown.",
        "coverage_rows": len(result["station_checks"]),
        "coverage": summary,
        "selective_coverage": selective_result,
        "contacts": residuals,
        "independent_validation": "PENDING",
        "monitored_telescopes": False,
        "claim_of_no_dip": False,
        "exclusions": [],
        "false_exclusion_rate": None,
    }


def canonical():
    return (json.dumps(replay(), sort_keys=True, indent=2) + "\n").encode("ascii")


if __name__ == "__main__":
    require(canonical() == (ROOT / "field/after.json").read_bytes())
    print(
        WHEN,
        "Zero supplied reports. Primary residual undefined. ABSTAIN. Independent validation pending.",
    )
