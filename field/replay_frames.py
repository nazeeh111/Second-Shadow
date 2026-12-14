"""Simulate the entire clock log for one set of printed positions. Uses no personal data."""

import csv
import json
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

from attrition import simulated

from . import frames

ROOT = frames.HERE.parent


def pretend(log_commitment, clips, report, eligible):
    """Fixture only. No observer or real-record authorization is inferred here."""
    raw = frames.apply(clips, report, log_commitment)
    witness = report.with_name("simulated-budget.csv")
    with witness.open("w", newline="") as stream:
        out = csv.writer(stream)
        out.writerow(frames.AUDIT)
        for k in sorted(eligible):
            out.writerow([raw["review_sha256"], k, 10000, 20000, 10000])
    return frames.apply(clips, report, log_commitment, witness)


def example():
    work = ROOT / ".work"
    work.mkdir(exist_ok=True)
    with (ROOT / "sites.csv").open() as stream:
        sites = {r["ID"]: r for r in csv.DictReader(stream)}
    grid = [f"A{i:+d}" for i in [*range(-92, -83), *range(64, 75)]]
    start = frames.pins()[0]
    with TemporaryDirectory(dir=work, ignore_cleanup_errors=True) as folder:
        log = Path(folder) / "simulated-frames.csv"
        report = log.with_name("simulated-reports.csv")
        simulated(sites, grid + ["B-89"], report)
        with log.open("w", newline="") as stream:
            writer = csv.writer(stream, lineterminator="\n")
            writer.writerow(frames.COLUMNS)
            for i in range(9641):
                utc = (start + timedelta(milliseconds=25 * i)).strftime(
                    "%Y-%m-%dT%H:%M:%S.%fZ"
                )
                for tag in grid + ["B-89"]:
                    quality = "cloud" if i == 4800 and tag == "A-89" else "ok"
                    writer.writerow((tag, i, utc, 22500, 22500, 3000, 0, quality))
        digest, clips = frames.load(log)
        scenarios = {
            "without_attestation": frames.apply(clips, report, digest),
            "all_reports": pretend(
                digest, clips, report, set(grid + ["B-89"]) - {"A-89"}
            ),
        }
        simulated(sites, grid, report)
        scenarios["no_backup"] = pretend(digest, clips, report, set(grid) - {"A-89"})
        summary = {
            k: (
                v["logged"],
                v["timing_pass"],
                v["usable_count"],
                v["without_supporting_frames"],
                v["hypothetical_upper_percent"]["1"],
            )
            for k, v in scenarios.items()
        }
        frames.require(
            summary
            == {
                "without_attestation": (21, 20, 20, 1, 100),
                "no_backup": (21, 20, 19, 1, 100),
                "all_reports": (21, 20, 20, 1, 4),
            }
            and all(
                v["field"] == "ABSTAIN" and not v["field_credit"]
                for v in scenarios.values()
            ),
            "A simulated loss changed.",
        )
    return {
        "evidence": "synthetic UTC, telemetry and returns only",
        "actual_observers": 0,
        "frames": 9641 * 21,
        "plan": frames.PLAN,
        "log_commitment": digest,
        "scenarios": scenarios,
    }


if __name__ == "__main__":
    result = example()
    path = frames.HERE / "frame-replay.json"
    frames.require(json.loads(path.read_bytes()) == result, "Different demonstration.")
    print(
        result["frames"],
        "synthetic frames. No backup 100%. With backup and stipulated budgets 4%. Field ABSTAIN.",
    )
