"""Build and verify the allowlisted, offline East Asia observer packet."""

import argparse
import csv
import hashlib
import io
import json
import stat
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[2]
DEST = BASE / "docs" / "aeolia30.zip"
ROOT = "Aeolia-111934/"
REV = "a04d00d56c1a813a2a7bc4828c648ab52a1fe0b0"
ORIGINAL = "eafda3bf10d66ea8a1431b6cabec4f92be541cbc"


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def checked(path, root=BASE):
    require(
        path.is_file() and path.resolve() == path and path.is_relative_to(root),
        "unexpected packet path",
    )
    return path.read_bytes()


def public():
    sources = json.loads(checked(HERE / "sources.json"))
    require(
        sources["revision"] == REV
        and sources["forecast"] == ORIGINAL
        and len(sources["members"]) == 71,
        "inventory",
    )
    out = {}
    for name, (path, pin) in sources["members"].items():
        require(
            ".." not in Path(name).parts
            and not name.startswith("/")
            and not name.startswith("."),
            "unsafe member",
        )
        data = checked(BASE / path)
        require(digest(data) == pin, "pinned file differs " + path)
        out[name] = data
    header = ["timing30.csv", "contacts30.csv", "roster.csv"]
    require(
        all(len(out[k].splitlines()) == 1 and out[k].endswith(b"\n") for k in header),
        "edited form",
    )
    forecast = json.loads(out["analysis/cadence/east/forecast.json"])
    require(
        forecast["event"] == 111934
        and forecast["star_dr3"] == "3376075917951396096"
        and forecast["recording_utc"] == ["15:54:45", "16:00:15"]
        and forecast["date"] == "2026-12-30"
        and forecast["field_validation"] == "PENDING"
        and forecast["null_action"] == "ABSTAIN"
        and not forecast["confirmed_deployments"]
        and not forecast["exclusions"],
        "stale schedule",
    )
    refs = list(csv.DictReader(io.StringIO(out["aeolia30.csv"].decode())))
    require(
        len(refs) == 14
        and all(
            (r["event"], r["deployment"], r["decision"])
            == ("111934", "SIMULATED", "ABSTAIN")
            for r in refs
        ),
        "private or wrong station",
    )
    require(
        [r["east_deg"] for r in refs if r["kind"] == "alternate"]
        == ["112.25", "116.75", "120.25"]
        and [r["east_deg"] for r in refs if r["mask"] == "water"]
        == ["118", "119", "120", "122"],
        "map change",
    )
    out.update({k: checked(HERE / k) for k in ("index.html", "verify.py")})
    guide = out["index.html"].decode()
    for word in (
        "3376075917951396096",
        "15:54:45",
        "16:00:15",
        "23:54:45",
        "00:00:15",
        "Abstain from exclusion",
        "frame-check.html#111934",
        "20–25 ms",
        "22.5 ms",
        "5 ms",
    ):
        require(word in guide, "missing guide term " + word)
    roots = (b"/" + b"Users/", b"/" + b"home/", b":\\Users\\")
    require(
        not any(root in data for data in out.values() for root in roots),
        "private path",
    )
    out["SHA256SUMS"] = "".join(
        f"{digest(out[name])}  {name}\n" for name in sorted(out)
    ).encode("ascii")
    return out


def render(files):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_STORED) as z:
        for name, raw in sorted(files.items()):
            info = zipfile.ZipInfo(ROOT + name, date_time=(2026, 12, 29, 0, 0, 0))
            info.create_system = 3
            info.external_attr = (stat.S_IFREG | 0o644) << 16
            z.writestr(info, raw)
    return stream.getvalue()


def compare(blob, files):
    require(len(blob) < 2_000_000, "archive size")
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        require(
            z.namelist() == [ROOT + f for f in sorted(files)],
            "unexpected or repeated file",
        )
        for name, body in files.items():
            item = z.getinfo(ROOT + name)
            require(
                item.file_size == len(body)
                and item.compress_type == zipfile.ZIP_STORED
                and stat.S_ISREG(item.external_attr >> 16)
                and z.read(item) == body,
                "member mismatch",
            )
    require(blob == render(files), "nondeterministic archive")
    return digest(blob)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--create", action="store_true", help="initial creation only")
    args = cli.parse_args()
    files = public()
    if args.create:
        payload = render(files)
        compare(payload, files)
        with DEST.open("xb") as f:
            f.write(payload)
    data = checked(DEST)
    print(
        compare(data, files),
        len(data),
        "bytes",
        len(files),
        "public files. Event 111934, ABSTAIN.",
    )


if __name__ == "__main__":
    main()
