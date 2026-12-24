"""Verify the order of the East Asia plan, public regional runs and forecast."""

import argparse
import json
import subprocess
from datetime import datetime
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
LOG = HERE / "history.json"
DIGEST = "7ddcdf50fc00cad7d4b49481aa891f28a36f8084274acb59ed63eb1635e115f7"
PREFIX = "cadence/east/"
REPO = "nazeeh111/Second-Shadow"
WORKFLOWS = [
    "replay",
    "region",
    "region",
    "region",
    "region",
    "replay",
    "replay",
    "paper",
    "guide",
]
WHEN = datetime.fromisoformat("2026-12-30T15:54:45Z")
# Stage when each primary record first appears. Do not repin the forecast
# if a later document, display or software implementation changes.
INTRODUCED = {
    PREFIX + "plan.md": 0,
    PREFIX + "sources.py": 1,
    PREFIX + "files.json": 2,
    PREFIX + "chart.json": 2,
    PREFIX + "stellar.py": 2,
    PREFIX + "stellar.json": 3,
    PREFIX + "clock.json": 3,
    PREFIX + "verify.py": 3,
    PREFIX + "forecast.json": 5,
    PREFIX + "offsets.json": 5,
    "docs/aeolia30.html": 6,
    "docs/aeolia30.pdf": 6,
}
FIXED = {
    "plan.md": "c0a65d288f2937d62624ce0a8b797b01c72c6b51f3c5614a5e7d29a17d318c7d",
    "forecast.json": "96d5f8fe98aae9c1d1d554c8a509a40eb54a7d6ab24dcb2f4fe09265e22d4356",
    "files.json": "1cb37c415d9c6bd23798fb925fd5d6be407af101888ad1beec011e6e8086e170",
    "stellar.json": "ad4e9369b608140c93bd756c7d7413d599871722ee1ce800b66568971a26b786",
    "clock.json": "21a46b1853363e74eae83eedfecfbd049f213c2475260f3a71695cb52aa7e739",
}


def require(value, label):
    if not value:
        raise ValueError("review event 111934 " + label)


def chronology(rows):
    phases = []
    previous = None
    require(len({r["id"] for r in rows}) == len(WORKFLOWS), "run count")
    for i, (row, name) in enumerate(zip(rows, WORKFLOWS, strict=True)):
        require(
            row["path"] == f".github/workflows/{name}.yml"
            and row["conclusion"] == "success"
            and row["head_branch"] == "main"
            and row["event"] == ("push" if name == "replay" else "workflow_dispatch")
            and type(row["run_attempt"]) is int
            and row["run_attempt"] == 1,
            "workflow",
        )
        a, b, c = (
            datetime.fromisoformat(row[k])
            for k in ("created_at", "run_started_at", "updated_at")
        )
        require(a <= b <= c < WHEN and (previous is None or previous < a), "order")
        # The two publishing checks overlap the replay of the same guide revision.
        if i < 6:
            previous = c
        else:
            require(row["head_sha"] == rows[6]["head_sha"], "publication")
        phases.append(row["head_sha"])
    require(len(set(phases)) == 7, "revisions")
    return phases[:7]


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, timeout=90)


def trees(phases):
    for i, rev in enumerate(phases):
        if i:
            git("merge-base", "--is-ancestor", phases[i - 1], rev)
        listed = git("ls-tree", "-r", "--name-only", rev, "--", *INTRODUCED)
        require(
            set(listed.decode().splitlines())
            == {p for p, n in INTRODUCED.items() if n <= i},
            "first appearance",
        )
        for name, digest in FIXED.items():
            path = PREFIX + name
            if i >= INTRODUCED[path]:
                require(
                    sha256(git("show", rev + ":" + path)).hexdigest() == digest, name
                )
    git("merge-base", "--is-ancestor", phases[-1], "HEAD")
    require(
        git("ls-tree", "-r", "--name-only", phases[0], "--", PREFIX)
        .decode()
        .splitlines()
        == [PREFIX + "plan.md"],
        "plan tree",
    )
    matches = (
        ("stellar.py", 2, 3),
        ("stellar.py", 2, 4),
        ("verify.py", 3, 4),
        ("chart.json", 2, 5),
        ("offsets.json", 5, 6),
    )
    for name, x, y in matches:
        require(
            git("show", phases[x] + ":" + PREFIX + name)
            == git("show", phases[y] + ":" + PREFIX + name),
            name,
        )


def check(raw, *, history=False, live=False):
    require(sha256(raw).hexdigest() == DIGEST, "receipt")
    rows = json.loads(raw)
    phases = chronology(rows)
    for name, digest in FIXED.items():
        require(sha256((HERE / name).read_bytes()).hexdigest() == digest, name)
    require(
        json.loads((HERE / "forecast.json").read_bytes())["contract_revision"]
        == phases[0],
        "plan link",
    )
    if history:
        trees(phases)
    if live:
        for row in rows:
            response = json.loads(
                subprocess.check_output(
                    ["gh", "api", f"repos/{REPO}/actions/runs/{row['id']}"], timeout=90
                )
            )
            require({k: response[k] for k in row} == row, "live metadata")
    return phases


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--history", action="store_true")
    p.add_argument("--live", action="store_true")
    args = p.parse_args()
    pids = check(LOG.read_bytes(), **vars(args))
    print(
        "111934 · nine public jobs before the window. Plan",
        pids[0],
        "forecast",
        pids[5],
    )
    print(
        "Git history",
        args.history,
        "live metadata",
        args.live,
        "field validation pending",
    )
