"""Recompute injections in isolation. Compare integer counts, tolerating libm drift."""

import json
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parent


def load(p):
    return json.loads(p.read_text())


def counts(path):
    data = load(path / "report.json")
    return {
        (x["file"], x["D"], x["b_R"], x["f"]): (x["hits"], x["N"])
        for x in data["cells"]
    }


def main():
    with TemporaryDirectory(dir=ROOT, ignore_cleanup_errors=True) as d:
        target = Path(d) / "dips"
        source = ROOT / "dips"
        shutil.copytree(
            source,
            target,
            ignore=shutil.ignore_patterns(
                "__pycache__", "report.json", "results.json", "scores.csv"
            ),
        )
        for s in ["trial.py", "transfer.py"]:
            subprocess.run(
                [sys.executable, s], cwd=target, check=True, stdout=subprocess.DEVNULL
            )
        if counts(source) != counts(target):
            raise ValueError("Development counts changed")
        a, b = (load(x / "transfer/results.json") for x in (source, target))
        for k in ("selected", "dates", "total_files", "total", "per_size"):
            if a[k] != b[k]:
                raise ValueError("Transfer mismatch " + k)
        print("PASS · matched every development cell and each transfer station")


if __name__ == "__main__":
    main()
