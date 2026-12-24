"""Check the published forecast and replay only the inputs available at intake."""

import argparse
import hashlib
import io
import json
import subprocess
from datetime import datetime, timezone

from field import after as earlier

from .. import north_frames
from . import check, contacts, history

AS_OF = "2026-12-24T12:42:03Z"
SNAPSHOT = "deb24898470ed887d69b2602ebd93ba67b9784f0"
PUBLISHED = "dbbc3616bf6aeeeb4bb823ca6e506e44e5cbddd1"
RUN = 50711252757
PINS = {
    "cadence/field23/forecast.json": check.ID,
    "cadence/field23/contacts.csv": "54d05158a39b8d1164b46d72514c8103ed564f4e8e1d5002e5bd429d4b8aadb4",
    "docs/contacts23.csv": "54d05158a39b8d1164b46d72514c8103ed564f4e8e1d5002e5bd429d4b8aadb4",
    "docs/timing23.csv": "2a2b5f473594f6dd5ea2963cae0b509d64c67731221f04016e85d232cc8a1349",
    "field/after.json": "0dd33e3b8f400a525880dee5347918886db4696cf35a1d0227cf900386758a01",
}


def require(ok):
    if not ok:
        raise ValueError("Unverified return check. Keep any new measurements private.")


def chronology(stamp, doc, start, end):
    def utc(value):
        t = datetime.fromisoformat(value)
        require(value.endswith("Z") and t.tzinfo is timezone.utc)
        return t

    require(
        set(doc)
        == {
            "id",
            "path",
            "head_sha",
            "run_attempt",
            "event",
            "head_branch",
            "status",
            "conclusion",
            "created_at",
            "updated_at",
        }
        and doc["id"] == RUN
        and doc["path"] == ".github/workflows/replay.yml"
        and doc["event"] == "push"
        and doc["head_branch"] == "main"
        and doc["head_sha"] == PUBLISHED
        and type(doc["run_attempt"]) is int
        and doc["run_attempt"] == 1
        and doc["status"] == "completed"
        and doc["conclusion"] == "success"
        and utc(doc["created_at"]) <= utc(doc["updated_at"]) < start < end < utc(stamp)
    )


def replay(*, git=False, network=False):
    receipt = json.loads((check.HERE / "published.json").read_bytes())
    start, end = north_frames.ZERO, north_frames.STOP
    chronology(AS_OF, receipt, start, end)
    if network:
        remote = json.loads(
            subprocess.check_output(
                ["gh", "api", f"repos/{history.REPO}/actions/runs/{RUN}"], timeout=60
            )
        )
        require(receipt == {k: remote[k] for k in receipt})
    if git:
        history.git("merge-base", "--is-ancestor", history.PINS[-1][1], PUBLISHED)
        history.git("merge-base", "--is-ancestor", PUBLISHED, SNAPSHOT)
        history.git("merge-base", "--is-ancestor", SNAPSHOT, "HEAD")
    data = {}
    for name, pin in PINS.items():
        data[name] = earlier.pinned(check.ROOT / name, pin)
        if git:
            for commit in (PUBLISHED, SNAPSHOT):
                require(
                    hashlib.sha256(history.git("show", commit + ":" + name)).hexdigest()
                    == pin
                )
    history.verify(json.loads((check.HERE / "history.json").read_bytes()), git, network)
    planned = check.validate()
    require(
        planned["event"] == 111927
        and planned["date"] == "2026-12-23"
        and planned["recording_utc"] == [x.strftime("%H:%M:%S") for x in (start, end)]
        and planned["station_minimum"] is None
        and planned["null_action"] == "ABSTAIN"
    )
    follow = contacts.read(io.StringIO(data["docs/contacts23.csv"]))
    timing = north_frames.check(io.BytesIO(data["docs/timing23.csv"].encode("ascii")))
    historical = earlier.replay()
    require(
        historical == json.loads(data["field/after.json"])
        and historical["coverage_rows"] == 0
    )
    require(
        follow["reports"] == 0
        and follow["directions"] is None
        and not follow["review_required"]
        and not follow["field_credit"]
        and timing["quality"] == {}
        and timing["duty_lower_ppm"] is None
        and not timing["passes_timing_only"]
        and not timing["field_credit"]
    )
    return {
        "event": planned["event"],
        "star_dr3": planned["star_dr3"],
        "window_utc": [v.strftime("%Y-%m-%dT%H:%M:%SZ") for v in (start, end)],
        "as_of_utc": AS_OF,
        "available_at_revision": SNAPSHOT,
        "first_public_replay": receipt,
        "input_sha256": PINS,
        "scope": "No files supplied to the project beyond the empty templates. Observation elsewhere is unknown.",
        "contacts": follow,
        "timing": timing,
        "usable_recordings": 0,
        "miss_upper": 1,
        "primary_residual_s": None,
        "secondary_status": "UNOBSERVED IN SUBMITTED DATA",
        "claim_of_no_dip": False,
        "field": "ABSTAIN",
        "exclusions": [],
        "independent_validation": "PENDING",
        "false_exclusion_rate": None,
        "previous_event": {
            "event": 111926,
            "supplied_rows": historical["coverage_rows"],
            "usable_count": historical["coverage"]["usable_count"],
        },
    }


def canonical(**kwargs):
    return (json.dumps(replay(**kwargs), indent=2, sort_keys=True) + "\n").encode(
        "ascii"
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        "--history", action="store_true", help="Check the full Git history"
    )
    cli.add_argument(
        "--live", action="store_true", help="Compare public GitHub workflow metadata"
    )
    args = cli.parse_args()
    require(
        canonical(git=args.history, network=args.live)
        == (check.HERE / "after.json").read_bytes()
    )
    print(
        AS_OF, "111927. No reports supplied, residual undefined, miss bound 1. ABSTAIN."
    )
