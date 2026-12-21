"""Bind the plan to the public push before the two recorded regional jobs."""

import argparse
import hashlib
import json
import subprocess
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
REPO = "nazeeh111/Second-Shadow"
PINS = [
    (50705478955, "fcfce6b4f6e7e0aad6467f7796be268668467667", "push", "replay"),
    (
        50706445133,
        "a25782922c7c093edaf3be6f548edcb9e51aab75",
        "workflow_dispatch",
        "region",
    ),
    (
        50707192659,
        "f9ec873093bc64153aa043581ad187e94128e8d7",
        "workflow_dispatch",
        "region",
    ),
]
PLAN = "3bee68cf04e76f439a7351041043c54f114ced06aabc556c3d0ca6dfe66ca85f"
KEYS = {
    "id",
    "path",
    "head_sha",
    "event",
    "run_started_at",
    "created_at",
    "updated_at",
    "conclusion",
}


def ensure(test):
    if not test:
        raise ValueError("Check public history and registration.")


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def verify(rows, history=False, network=False):
    ensure(hashlib.sha256((HERE / "plan.md").read_bytes()).hexdigest() == PLAN)
    prev = None
    for row, (i, commit, event, wf) in zip(rows, PINS, strict=True):
        ensure(
            set(row) == KEYS
            and (row["id"], row["head_sha"], row["event"]) == (i, commit, event)
            and row["path"] == f".github/workflows/{wf}.yml"
            and row["conclusion"] == "success"
        )
        a, b, c = [
            datetime.fromisoformat(row[k])
            for k in ("created_at", "run_started_at", "updated_at")
        ]
        ensure(
            a <= b <= c < datetime.fromisoformat("2026-12-23T07:12:45Z")
            and (prev is None or prev < a)
        )
        prev = c
        if history:
            ensure(
                hashlib.sha256(
                    git("show", commit + ":cadence/field23/plan.md")
                ).hexdigest()
                == PLAN
            )
            git("merge-base", "--is-ancestor", PINS[0][1], commit)
            if event == "push":
                ensure(
                    not git(
                        "ls-tree",
                        commit,
                        "--",
                        "cadence/field23/stellar.py",
                        "cadence/field23/stellar.json",
                    )
                )
            else:
                ensure(
                    git("show", commit + ":cadence/field23/stellar.py")
                    == (HERE / "stellar.py").read_bytes()
                )
        if network:
            response = json.loads(
                subprocess.check_output(
                    ["gh", "api", f"repos/{REPO}/actions/runs/{i}"], timeout=90
                )
            )
            ensure({k: response[k] for k in KEYS} == row)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--history", action="store_true")
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    verify(json.loads((HERE / "history.json").read_bytes()), args.history, args.live)
    print(
        "Plan before the registered regional reads. History checked",
        args.history,
        "Live metadata checked",
        args.live,
    )
