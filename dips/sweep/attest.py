"""Verify exact public jobs and the two stages of this archived-noise challenge.

By default this checks the bounded local receipts. --fetch independently
obtains fresh metadata and annotations from the GitHub API using gh. No
token or private account detail enters the receipts. --history compares the
analysis with the isolated ancestor commit in a full Git checkout.
"""

import argparse
import base64
import json
import re
import subprocess
import zlib
from datetime import datetime
from pathlib import Path

from .source import HERE, ROOT, need, package, save_or_check, seal

STUDY = "d7cfe347dfce33b5b4ca6f990cf0b55c112487e3"
PARENT = "fd4ddb9b8604d5b07ce090cb329351e5184fd499"
BINDING = "8284e24e458a91aedbaef41c856cac30d45efa2e957aebc18679740843fd22d1"
REPO = "nazeeh111/Second-Shadow"
WORKFLOW = ".github/workflows/nights.yml"
STAGES = ("commit", "confirm")
GROUPS = "abcd"
PREFIX = b"arrival-coverage-v1\0"
STEP = "Keep the first complete answer sealed and confirm it on a fresh runner"
FLOOR = "2026-12-20T00:32:54Z"


def get(path):
    return json.loads(
        subprocess.check_output(["gh", "api", f"repos/{REPO}/{path}"], timeout=90)
    )


def validate(record, group, stage, spec):
    pin = spec["commitment"]
    name = f"Archive sweep-{stage} group {group}" + (
        " " + pin if stage == "confirm" else ""
    )
    key = "first_run" if stage == "commit" else "confirm_run"
    need(
        record["id"] == spec[key]
        and record["head_sha"] == spec["revision"] == STUDY
        and record["head_branch"] == "main"
        and record["repository"] == REPO
        and record["run_attempt"] == 1
        and record["path"] == WORKFLOW
        and record["event"] == "workflow_dispatch"
        and record["display_title"].strip() == name
        and record["status"] == "completed"
        and record["conclusion"] == "success"
        and type(record["job"]) is int
        and record["job"] > 0
        and record["step"] == STEP,
        "wrong workflow, commit or challenge",
    )
    times = [
        FLOOR,
        record["created_at"],
        record["run_started_at"],
        record["completed_at"],
    ]
    for t in times:
        need(
            datetime.strptime(t, "%Y-%m-%dT%H:%M:%S%z").strftime("%Y-%m-%dT%H:%M:%SZ")
            == t,
            "run time",
        )
    need(times == sorted(times), "job predates the study freeze")
    need(
        record["commitment"] == pin and re.fullmatch("[0-9a-f]{64}", pin),
        "different commitment",
    )


def decode(notes, group, packed=None):
    """Allow a short prefix only alongside the entire reproducible derivative."""
    title = "Sweep answer-" + group
    rows = [item["message"].split() for item in notes if item["title"] == title]
    summary = [k for k in rows if k[0] == "summary"]
    need(len(summary) == 1 and len(summary[0]) == 4, "incomplete summary")
    _, length, nchars, expected = summary[0]
    payload = [item for item in rows if item[0] == "part"]
    need(len(payload) == len(rows) - 1 and 0 < len(payload) <= 99, "partial response")
    out = ""
    for label, offset, chunk in sorted(payload, key=lambda row: int(row[1])):
        need(int(offset) == len(out) and 0 < len(chunk) <= 3000, "invalid part")
        out += chunk
    if packed is not None:
        expected_text = base64.b64encode(packed).decode("ascii")
        need(expected_text.startswith(out), "different published fragment")
        out = expected_text
    need(int(nchars) == len(out), "truncated disclosure")
    d = zlib.decompressobj()
    try:
        buf = d.decompress(base64.b64decode(out, validate=True), 64 * 1024 * 1024)
    except zlib.error as exc:
        raise ValueError("invalid compressed disclosure") from exc
    need(
        d.eof
        and not d.unused_data
        and not d.unconsumed_tail
        and len(buf) == int(length)
        and seal(buf) == expected,
        "incorrect disclosure",
    )
    return buf


def observe(group, stage, spec, archive=HERE):
    number = spec["first_run" if stage == "commit" else "confirm_run"]
    need(type(number) is int and number > 0, "invalid job ID")
    path = f"actions/runs/{number}"
    raw = get(path)
    fields = (
        "id",
        "head_sha",
        "head_branch",
        "run_attempt",
        "created_at",
        "run_started_at",
        "path",
        "display_title",
        "event",
        "status",
        "conclusion",
    )
    record = {k: raw[k] for k in fields}
    record["repository"] = raw["repository"]["full_name"]
    jobs = get(path + "/jobs")
    need(jobs["total_count"] == 1 and len(jobs["jobs"]) == 1, "wrong jobs")
    job = jobs["jobs"][0]
    success = [s["name"] for s in job["steps"] if s["conclusion"] == "success"]
    need(
        job["run_id"] == number
        and job["head_sha"] == STUDY
        and job["conclusion"] == "success"
        and success.count(STEP) == 1,
        "missing challenge",
    )
    record.update(job=job["id"], completed_at=job["completed_at"], step=STEP)
    annotations = get(f"check-runs/{job['id']}/annotations?per_page=100")
    notes = [v for v in annotations if v["annotation_level"] == "notice"]
    pins = [
        row["message"].split() for row in notes if row["title"] == "Arrival commitment"
    ]
    if stage == "commit":
        need(
            pins == [[group, spec["commitment"]]]
            and not any((v["title"] or "").startswith("Sweep answer-") for v in notes),
            "bad first disclosure",
        )
        data = None
        record["commitment"] = pins[0][1]
    else:
        need(not pins, "ambiguous release")
        compressed = (archive / f"answer-{group}.zlib").read_bytes()
        data = decode(notes, group, compressed)
        chunks = [
            note["message"].split()
            for note in notes
            if note["title"] == "Sweep answer-" + group
        ]
        parts = sorted(
            (int(at), chunk)
            for label, at, chunk in (c for c in chunks if c[0] == "part")
        )
        prefix = "".join(v for _, v in parts).encode("ascii")
        record.update(
            raw_bytes=len(data),
            raw_sha256=seal(data),
            packed_bytes=len(compressed),
            packed_sha256=seal(compressed),
            visible_chars=len(prefix),
            prefix_sha256=seal(prefix),
        )
        record["commitment"] = seal(PREFIX + data)
    validate(record, group, stage, spec)
    return record, data


def history():
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=ROOT, timeout=90)

    need(
        git("rev-parse", STUDY + "^").decode().strip() == PARENT,
        "wrong pre-test revision",
    )
    path = "dips/sweep/binding.json"
    frozen = git("show", STUDY + ":" + path)
    need(
        seal(frozen) == BINDING and frozen == (ROOT / path).read_bytes(),
        "changed freeze",
    )
    for name, digest in json.loads(frozen)["files"].items():
        need(seal((ROOT / name).read_bytes()) == digest, "working copy drift")

    # Read all blobs in one process. This also checks the committed ancestors
    # without consulting untracked raw tables or private working files.
    def batch(names):
        req = "".join(f"{rev}:{name}\n" for rev, name in names)
        chunks = subprocess.check_output(
            ["git", "cat-file", "--batch"], input=req.encode(), cwd=ROOT, timeout=90
        )
        for rev, name in names:
            line, sep, chunks = chunks.partition(b"\n")
            _, kind, n = line.split()
            need(
                kind == b"blob" and sep and int(n) < len(chunks), "incomplete ancestor"
            )
            need(
                chunks[: int(n)] == (ROOT / name).read_bytes() and chunks[int(n)] == 10,
                "different ancestor " + name,
            )
            chunks = chunks[int(n) + 1 :]
        need(not chunks, "unexpected blobs")

    names = [(STUDY, k) for k in json.loads(frozen)["files"]]
    # The subsequent transport mode leaves the actual experiment immutable.
    need(
        seal(git("show", STUDY + ":" + WORKFLOW))
        == "b8603eec5903a7b3ada1ee12a36372e461214e270e77a57465034ea24a6366f9",
        "different dispatch procedure",
    )
    names += [
        (PARENT, "dips/sweep/" + file)
        for file in (
            "plan.md",
            "frame.json",
            "cohort.json",
            "inputs.md",
            *("times-" + g + ".json" for g in GROUPS),
        )
    ]
    batch(names)
    for name in (
        "disclosure",
        "decisions",
        "receipts",
        *("answer-" + g for g in GROUPS),
    ):
        need(
            not git("ls-tree", STUDY, "--", f"dips/sweep/{name}.json"),
            "answers in freeze",
        )


def validate_all(book, receipts, bodies):
    need(set(book) == set(receipts) == set(bodies) == set(GROUPS), "incomplete archive")
    jobs = set()
    runs = set()
    for group in GROUPS:
        entry = book[group]
        need(
            set(receipts[group]) == set(STAGES)
            and entry["first_run"] < entry["confirm_run"],
            "stages",
        )
        for stage, row in receipts[group].items():
            validate(row, group, stage, entry)
            runs.add(row["id"])
            jobs.add(row["job"])
        raw = bodies[group]
        doc = json.loads(raw)
        need(
            package(doc) == raw
            and doc["binding"] == BINDING
            and doc["clock_revision"] == PARENT
            and doc["group"] == group
            and doc["field_credit"] is False
            and doc["decision"] == "ABSTAIN"
            and seal(PREFIX + raw) == entry["commitment"],
            "unbound evidence",
        )
    need(len(jobs) == len(runs) == 8, "job reuse")
    need(
        max(x["commit"]["completed_at"] for x in receipts.values())
        < min(x["confirm"]["created_at"] for x in receipts.values()),
        "a result was revealed before all seals",
    )


def obtain(book, archive=HERE):
    receipts = {g: {} for g in GROUPS}
    bodies = {}
    need(set(book) == set(GROUPS), "missing group")
    for stage in STAGES:
        for g in GROUPS:
            row, raw = observe(g, stage, book[g], archive)
            receipts[g][stage] = row
            if raw is not None:
                bodies[g] = raw
            print(stage, g, row["id"], row["commitment"], flush=True)
    validate_all(book, receipts, bodies)
    return receipts, bodies


def validate_packed(packed, record, body):
    encoded = base64.b64encode(packed)
    n = record["visible_chars"]
    need(
        seal(body) == record["raw_sha256"]
        and len(body) == record["raw_bytes"]
        and len(packed) == record["packed_bytes"]
        and seal(packed) == record["packed_sha256"]
        and 0 < n <= len(encoded)
        and seal(encoded[:n]) == record["prefix_sha256"],
        "improper transport",
    )
    d = zlib.decompressobj()
    need(
        d.decompress(packed, len(body) + 1) == body
        and d.eof
        and not d.unused_data
        and not d.unconsumed_tail,
        "different compressed file",
    )


def files(book, receipts, bodies, archive=HERE):
    binaries = {}
    for g in GROUPS:
        name = f"answer-{g}.zlib"
        data = (archive / name).read_bytes()
        validate_packed(data, receipts[g]["confirm"], bodies[g])
        binaries[HERE / name] = data
    return {
        **binaries,
        HERE / "disclosure.json": package(book),
        HERE / "receipts.json": package(receipts),
        **{HERE / f"answer-{g}.json": data for g, data in bodies.items()},
    }


def offline():
    book = json.loads((HERE / "disclosure.json").read_bytes())
    receipts = json.loads((HERE / "receipts.json").read_bytes())
    bodies = {g: (HERE / f"answer-{g}.json").read_bytes() for g in GROUPS}
    validate_all(book, receipts, bodies)
    for path, raw in files(book, receipts, bodies).items():
        need(raw == path.read_bytes() and not path.is_symlink(), "receipt drift")
    return book, receipts, bodies


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--fetch", action="store_true", help="obtain each job, title and public result"
    )
    p.add_argument(
        "--history", action="store_true", help="compare the original Git objects"
    )
    p.add_argument(
        "--collect",
        type=Path,
        help="initial receipt ledger, requires --fetch and --history",
    )
    p.add_argument(
        "--archive",
        type=Path,
        help="directory of independently recovered zlib streams during initial capture",
    )
    opt = p.parse_args()
    need(
        bool(opt.collect) == bool(opt.archive),
        "initial recovery requires both the receipts and archive",
    )
    need(
        not opt.collect or (opt.fetch and opt.history),
        "initial capture requires both live checks",
    )
    if opt.history:
        history()
    if opt.collect:
        book = json.loads(opt.collect.read_bytes())
        receipts, bodies = obtain(book, opt.archive)
        bundle = files(book, receipts, bodies, opt.archive)
        need(
            all(
                not file.is_symlink()
                and (not file.exists() or file.read_bytes() == body)
                for file, body in bundle.items()
            ),
            "existing receipts differ",
        )
        for file, body in bundle.items():
            save_or_check(file, body)
    book, receipts, bodies = offline()
    if opt.fetch and not opt.collect:
        need(obtain(book) == (receipts, bodies), "different public receipts")
    print("Four committed groups, four independent reruns. Field decision ABSTAIN.")
    print("Live metadata checked", opt.fetch, "Git ancestors checked", opt.history)


if __name__ == "__main__":
    main()
