"""Check a saved kit through the independent reader without executing received code."""

import io
import json
import shlex
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent


def check(ok):
    if not ok:
        raise ValueError("invalid reserve kit")


def verify(raw):
    check(len(raw) <= 4_000_000)
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        files = {
            "roster.csv",
            "proof.json",
            "instructions.txt",
            "check.py",
            "license.txt",
        }
        received = "usable.txt" in z.namelist()
        if received:
            files.add("usable.txt")
        check(set(z.namelist()) == files and len(z.namelist()) == len(files))
        check(
            all(
                r.compress_type == zipfile.ZIP_STORED and r.file_size < 3_000_000
                for r in z.infolist()
            )
        )
        check(z.testzip() is None)
        check(z.read("check.py") == (HERE / "check.py").read_bytes())
        check(z.read("license.txt") == (HERE.parent / "LICENSE").read_bytes())
        d = json.loads(z.read("proof.json"))
        check(received == (d["received"] is not None))
        check(z.read("roster.csv") == d["roster"].encode("ascii"))
        lines = z.read("instructions.txt").decode().splitlines()
        (line,) = [s for s in lines if s.startswith("python3 ")]
        command = shlex.split(line)
        expected = [
            "python3",
            "-IB",
            "check.py",
            "roster.csv",
            "proof.json",
            "--loss",
            d["loss"],
            "--spares",
            str(d["spares"]),
            "--warning",
            str(d["warning"]),
        ]
        if received:
            expected.extend(["--usable", "usable.txt"])
        check(command == expected)
        if d["status"] == "planned":
            for policy in ["best", "flexible"]:
                plan = d[policy]
                check("Activate " + ", ".join(plan["initial"]["sites"]) in lines)
                for event in plan["action"]:
                    if event["add"]:
                        check(
                            "Lose "
                            + ", ".join(event["out"])
                            + " -> activate "
                            + ", ".join(event["add"])
                            in lines
                        )
        with tempfile.TemporaryDirectory() as out:
            for file in (
                ["roster.csv", "proof.json", "usable.txt"]
                if received
                else ["roster.csv", "proof.json"]
            ):
                (Path(out) / file).write_bytes(z.read(file))
            result = subprocess.run(
                [sys.executable, "-IB", str(HERE / "check.py"), *expected[3:]],
                cwd=out,
                timeout=90,
                capture_output=True,
                check=False,
            )
            check(result.returncode == 0)
            print(result.stdout.decode().strip())


if __name__ == "__main__":
    verify(sys.stdin.buffer.read(4_000_001))
