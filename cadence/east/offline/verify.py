"""Read-only checks for the extracted East Asia packet. Use python3 -IB verify.py."""

import hashlib
import io
import json
import re
import sys
from datetime import timedelta
from pathlib import Path

BASE = Path(__file__).resolve().parent
CODE = BASE / "analysis"


def require(ok):
    if not ok:
        raise ValueError("packet or input failed")


def validate():
    require(
        sys.version_info >= (3, 12) and sys.flags.isolated and sys.dont_write_bytecode
    )
    sums = BASE / "SHA256SUMS"
    require(sums.is_file() and not sums.is_symlink() and sums.stat().st_size < 25000)
    rows = sums.read_text(encoding="ascii").splitlines()
    require(len(rows) == 73)
    paths = []
    for line in rows:
        require(re.fullmatch(r"[0-9a-f]{64}  [a-zA-Z0-9_./-]+", line))
        name = line[66:]
        p = BASE / name
        require(p.is_relative_to(BASE) and ".." not in p.parts and p.resolve() == p)
        require(p.is_file() and p.stat().st_size <= 2_000_000)
        require(hashlib.sha256(p.read_bytes()).hexdigest() == line[:64])
        paths.append(name)
    require(paths == sorted(set(paths)))
    require(
        {
            "verify.py",
            "index.html",
            "aeolia30.html",
            "aeolia30.pdf",
            "timing30.csv",
            "contacts30.csv",
            "roster.csv",
            "analysis/cadence/east/forecast.json",
        }
        <= set(paths)
    )
    require(CODE.is_dir() and not CODE.is_symlink())
    # Import only the reviewed analysis tree. No plugins or added modules.
    for path in CODE.rglob("*"):
        require(not path.is_symlink())
        if path.is_file() and path.name not in (".DS_Store", "Thumbs.db"):
            require(path.relative_to(BASE).as_posix() in paths)
    sys.path.insert(0, str(CODE))
    from cadence.east import reconcile, returns

    return reconcile, returns


def demo(east, join):
    log = bytearray((BASE / "timing30.csv").read_bytes())
    for i in range(13201):
        t = (east.ZERO + timedelta(microseconds=25000 * i)).isoformat(
            timespec="microseconds"
        )
        iso = t.replace("+00:00", "Z")
        log.extend(f"LOCAL,{i},{iso},22500,22500,5000,0,ok\n".encode("ascii"))
    checked = east.timing(io.BytesIO(log))
    require(
        checked["event"] == 111934
        and checked["passes_timing_only"]
        and checked["quality"] == {"ok": 13201}
        and checked["field_credit"] is False
    )
    bad = bytes(log).replace(b",ok\n", b",cloud\n", 1)
    stop = east.timing(io.BytesIO(bad))
    require(
        not stop["passes_timing_only"]
        and "flagged" in stop["faults"]
        and not stop["field_credit"]
    )
    require(checked["log_commitment"] != stop["log_commitment"])
    roster = (BASE / "roster.csv").read_bytes() + b"C1,ABSENT\n"
    blank = (BASE / "contacts30.csv").read_bytes()
    row = b"C1,loss,unassessed,111934" + 12 * b"," + b"\n"
    missing = join.inspect(roster, blank + row, {}.__getitem__, set())
    require(
        missing["field"] == "ABSTAIN"
        and missing["field_credit"] is False
        and not missing["exclusions"]
        and missing["timing"] == {"declared_absent": 1}
    )
    suspect = east.contacts(
        io.StringIO((blank + row.replace(b"unassessed", b"ambiguous")).decode())
    )
    require(suspect["review_required"] and suspect["secondary_flags"] == 1)
    return {
        "examples": "synthetic",
        "event": 111934,
        "field": "ABSTAIN",
        "complete_clock": True,
        "cloud_passed": False,
        "absent_credit": False,
        "ambiguity": "REFER FOR INDEPENDENT REDUCTION",
        "field_validation": "PENDING",
        "exclusions": [],
        "field_credit": False,
        "files_verified": 73,
    }


def local(path):
    p = Path(path)
    require(p.is_absolute() and not p.is_symlink() and p.exists())
    real = p.resolve(strict=True)
    require(not real.is_relative_to(BASE) and not BASE.is_relative_to(real))
    return real


def read(args):
    join, east = validate()
    if not args:
        return demo(east, join), 0
    require(len(args) == 2)
    mode, name = args
    path = local(name)
    if mode == "timing":
        require(path.is_file())
        with path.open("rb") as f:
            result = east.timing(f)
        review = not result["passes_timing_only"]
    elif mode == "contacts":
        require(path.is_file())
        with path.open("rt", newline="", encoding="utf-8-sig") as f:
            result = east.contacts(f)
        review = result["review_required"]
    else:
        require(mode == "reconcile")
        result = join.load(path)
        review = result["review_required"]
    require(
        result["event"] == 111934
        and not result.get("field_credit")
        and not result.get("exclusions")
    )
    result.update(
        {
            "field": "ABSTAIN",
            "field_credit": False,
            "exclusions": [],
            "field_validation": "PENDING",
            "keep_private": True,
        }
    )
    # A timing digest commits to exact private bytes. It stays local.
    return result, 2 if review else 0


if __name__ == "__main__":
    try:
        body, status = read(sys.argv[1:])
    except Exception:  # noqa: BLE001 — avoid echoing any private path or row in a traceback.
        body = {
            "event": 111934,
            "field": "ABSTAIN",
            "field_credit": False,
            "exclusions": [],
            "review_required": True,
            "keep_private": True,
            "action": "Check the packet, Python 3.12+, -IB, external absolute path, event and evidence. Refer any candidate.",
        }
        status = 2
    print(json.dumps(body, sort_keys=True, indent=2))
    raise SystemExit(status)
