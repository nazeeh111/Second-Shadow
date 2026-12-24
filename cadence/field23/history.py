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
# The original workflow ran an event-specific reader. The current working
# reader also supports 111934. Verify each against its own source and keep
# the later replication separate from the dated observing decision.
ORIGINAL = "b0fb9ae49c52427f283d946940f14f1cbaece673c781e0246b42c49b75902de6"
SHARED = "162180fc2ccd3097a18a58a1a004741ed6f3928c9dc5b521f78a9dce4e28a6b6"
COMMON = {
    "stellar.json": "a6fe130facd353bf4067f411c8730e4cffb1c6488ff05d23e30912373ad517c9",
    "verify.py": "23b2d274cfec793cf8e7d689b1ec732cada455fe15155aa8c9500656678297b9",
}
CHECKED_AGAIN = (
    (51592645735, "5411e21594ed63fd1c2238d3d3ee26b1037b89c0", 159461555073),
    (51606490010, "38d6988e80d92f0672e50cafe6f98906a7f74c30", 159507796731),
)
ORIGINAL_JOBS = (156466924763, 156469279330)
STEP = "Verify all eight public inputs for the December 23 field"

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


def file_digest(data, expected):
    ensure(hashlib.sha256(data).hexdigest() == expected)


def snapshot(commit, pins):
    for path, pin in pins.items():
        file_digest(git("show", f"{commit}:cadence/field23/{path}"), pin)


def check_job(row, run, rev, job):
    ensure(
        row["id"] == job
        and row["run_id"] == run
        and row["head_sha"] == rev
        and row["conclusion"] == "success"
        and row["html_url"] == f"https://github.com/{REPO}/actions/runs/{run}/job/{job}"
        and [s["conclusion"] for s in row["steps"] if s["name"] == STEP] == ["success"]
    )


def github(path):
    return json.loads(
        subprocess.check_output(
            ["gh", "api", f"repos/{REPO}/actions/{path}"], timeout=90
        )
    )


def receipts(traces):
    """Compare only the nine public digest lines from each successful run."""
    pins = {}
    for file, stored in (
        (
            "files.json",
            "51627da69943964904ec6f3b3e485c4087d2766cb0ca14884f8493620548d4bb",
        ),
        (
            "associations.json",
            "32321e131e74f8041bea04cbe818c87bf803fc2393e6f028cc436e0abddd9fa0",
        ),
    ):
        raw = (ROOT / "field" / file).read_bytes()
        file_digest(raw, stored)
        obj = json.loads(raw)
        pins.update(obj.get("files", obj))
    ensure(len(pins) == 8 and sum(v["bytes"] for v in pins.values()) == 763066165)
    expected = ["STELLAR23_DIGEST " + COMMON["stellar.json"]] + [
        f"Verified {name} {v['bytes']} {v['sha256']}" for name, v in pins.items()
    ]
    jobs = [*ORIGINAL_JOBS, *(z[2] for z in CHECKED_AGAIN)]
    ensure(set(traces) == {str(j) for j in jobs})
    for key in traces:
        ensure(sorted(traces[key]) == sorted(expected))


def successor(history=False, network=False):
    """Post-event software checks cannot contribute negative observing evidence."""
    receipts(json.loads((HERE / "checksums.json").read_bytes()))
    for name, pin in {**COMMON, "stellar.py": SHARED}.items():
        file_digest((HERE / name).read_bytes(), pin)
    previous = PINS[-1][1]
    for run, commit, job in CHECKED_AGAIN:
        if history:
            git("merge-base", "--is-ancestor", previous, commit)
            snapshot(commit, {**COMMON, "stellar.py": SHARED, "plan.md": PLAN})
        if network:
            row = github(f"runs/{run}")
            ensure(
                row["id"] == run
                and row["head_sha"] == commit
                and row["path"] == ".github/workflows/region.yml"
                and row["head_branch"] == "main"
                and row["conclusion"] == "success"
                and row["event"] == "workflow_dispatch"
                and row["run_attempt"] == 1
                and row["created_at"] > "2026-12-24T12:42:03Z"
            )
            check_job(github(f"jobs/{job}"), run, commit, job)
        previous = commit
    if history:
        git("merge-base", "--is-ancestor", previous, "HEAD")
    if network:
        for (run, rev, _, _), job in zip(PINS[1:], ORIGINAL_JOBS, strict=True):
            check_job(github(f"jobs/{job}"), run, rev, job)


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
                snapshot(commit, {"stellar.py": ORIGINAL})
                if commit == PINS[-1][1]:
                    snapshot(commit, COMMON)
        if network:
            response = github(f"runs/{i}")
            ensure({k: response[k] for k in KEYS} == row)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--history", action="store_true")
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    verify(json.loads((HERE / "history.json").read_bytes()), args.history, args.live)
    successor(args.history, args.live)
    print(
        "Original and shared readers verified separately. Derived result",
        COMMON["stellar.json"],
    )
    print(
        "Plan before the registered regional reads. History checked",
        args.history,
        "Live metadata checked",
        args.live,
    )
