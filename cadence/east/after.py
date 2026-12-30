"""Reconstruct the first 111934 intake snapshot. Never look for private files.

The lack of submissions at intake is a dated project report. Public bytes can
establish the forecast and the contents of the submitted calculation, not who
else might have observed. Later returns require their own reconciliation.
"""

import argparse
import io
import json
from datetime import datetime, timezone
from hashlib import sha256
from itertools import pairwise

from . import check, history, reconcile, returns

AS_OF = "2026-12-30T16:56:12Z"
REVISION = "a21853f9064f152ca1681257a3341b33e0680acc"
FORECAST = "eafda3bf10d66ea8a1431b6cabec4f92be541cbc"
FORMS = "99d615f967523e3dfac5c37af50c08afc96218fa"
ROSTER = "d2e5fb3a92f02f7c2d8d6386e57d2f8fb1067b91"
RUN = 51595799638

INPUTS = {
    "cadence/east/forecast.json": (
        FORECAST,
        "96d5f8fe98aae9c1d1d554c8a509a40eb54a7d6ab24dcb2f4fe09265e22d4356",
    ),
    "docs/timing30.csv": (
        FORMS,
        "2a2b5f473594f6dd5ea2963cae0b509d64c67731221f04016e85d232cc8a1349",
    ),
    "docs/contacts30.csv": (
        FORMS,
        "54d05158a39b8d1164b46d72514c8103ed564f4e8e1d5002e5bd429d4b8aadb4",
    ),
    "cadence/east/roster.csv": (
        ROSTER,
        "2d4b3ee811b9afccb5f99b99861bb6c174a45dc193f971d59e9dd576a016d007",
    ),
}


def need(ok):
    if not ok:
        raise ValueError("Review the 111934 snapshot. Keep later evidence separate.")


def sequence(as_of, actions):
    stamp = datetime.fromisoformat(as_of)
    need(as_of.endswith("Z") and stamp.tzinfo is timezone.utc)
    history.chronology(actions)
    run = actions[5]
    need(
        run["head_sha"] == FORECAST
        and run["id"] == RUN
        and actions[6]["head_sha"] == FORMS
        and datetime.fromisoformat(run["updated_at"])
        < history.WHEN
        == returns.ZERO
        < returns.STOP
        < stamp
    )


def pinned(name, raw):
    need(sha256(raw).hexdigest() == INPUTS[name][1])
    if name.endswith(".csv"):
        need(len(raw.splitlines()) == 1)
    return raw


def preserve(source, git):
    baseline, _ = INPUTS[source]
    path = check.ROOT / source
    need(not path.is_symlink())
    data = pinned(source, path.read_bytes())
    if git:
        for revision in (baseline, REVISION):
            need(history.git("show", revision + ":" + source) == data)
    return data


def replay(*, git=False, live=False):
    archive = history.LOG.read_bytes()
    history.check(archive, history=git, live=live)
    actions = json.loads(archive)
    sequence(AS_OF, actions)
    if git:
        chain = [FORECAST, FORMS, ROSTER, REVISION, "HEAD"]
        for first, last in pairwise(chain):
            history.git("merge-base", "--is-ancestor", first, last)
        need(history.git("show", REVISION + ":cadence/east/history.json") == archive)
    data = {source: preserve(source, git) for source in INPUTS}
    event = check.validate()
    need(
        event == json.loads(data["cadence/east/forecast.json"])
        and event["event"] == 111934
        and event["date"] == "2026-12-30"
        and event["star_dr3"] == "3376075917951396096"
        and event["confirmed_deployments"] == 0
        and event["station_minimum"] is None
        and event["null_action"] == "ABSTAIN"
        and event["exclusions"] == []
    )
    try:
        reconcile.commitments(data["cadence/east/roster.csv"])
    except ValueError:
        # The empty header has no enrolled camera and cannot establish
        # completeness of follow-up. Never treat it as a successful audit.
        need(data["cadence/east/roster.csv"].strip() == b"camera,log_commitment")
    else:
        raise ValueError("An empty roster cannot establish completeness.")
    timing = returns.timing(io.BytesIO(data["docs/timing30.csv"]))
    contacts = returns.contacts(
        io.StringIO(data["docs/contacts30.csv"].decode("ascii"))
    )
    need(
        contacts["reports"] == 0
        and contacts["directions"] is None
        and not contacts["field_credit"]
        and timing["quality"] == {}
        and timing["duration_seconds"] == 330
        and timing["duty_lower_ppm"] is None
        and not timing["passes_timing_only"]
        and not timing["field_credit"]
    )
    return {
        "event": event["event"],
        "star_dr3": event["star_dr3"],
        "window_utc": [
            t.strftime("%Y-%m-%dT%H:%M:%SZ") for t in (returns.ZERO, returns.STOP)
        ],
        "as_of_utc": AS_OF,
        "available_at_revision": REVISION,
        "forecast_revision": FORECAST,
        "first_public_replay": actions[5],
        "history_sha256": sha256(archive).hexdigest(),
        "input_sha256": {k: v[1] for k, v in INPUTS.items()},
        "scope": "First project intake only. No submitted files. Observations elsewhere are unknown.",
        "camera_roster_established": False,
        "timing_template": timing,
        "contacts_template": contacts,
        "usable_recordings": 0,
        "credited_seconds": 0,
        "miss_upper": 1,
        "primary_residual_s": None,
        "secondary_status": "UNKNOWN",
        "claim_of_no_dip": False,
        "field": "ABSTAIN",
        "exclusions": [],
        "independent_validation": "PENDING",
        "false_exclusion_rate": None,
    }


def canonical(**options):
    return (json.dumps(replay(**options), indent=2, sort_keys=True) + "\n").encode(
        "ascii"
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument(
        "--history", action="store_true", help="Verify the full Git ancestry"
    )
    cli.add_argument(
        "--live", action="store_true", help="Check GitHub run metadata via gh"
    )
    opts = cli.parse_args()
    need(
        canonical(git=opts.history, live=opts.live)
        == (check.HERE / "after.json").read_bytes()
    )
    print(
        AS_OF,
        "111934 first intake. Zero recordings supplied. Outcome unknown. ABSTAIN.",
    )
