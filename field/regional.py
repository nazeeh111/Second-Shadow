"""Target region only. Verify each ESA bulk object before using any values."""

import argparse
import csv
import gzip
from hashlib import md5, sha256
import json
from pathlib import Path
from urllib.request import Request, urlopen

from . import catalog as cat, diagnostic as diag, manifest as meta
from .catalog import require

FILES = cat.WORK / "region"
BASE = cat.HERE
REGION = "5313"
PINS = "98501f970e3ef3b9648ba6b93704fa278a1f9db9396a6de6a67e8c8190ecf9a5"
SCOPE = "0ea085c535f2c329e64a255f6296d93c1b50a61802a0958cec72c5c5a2cd4945"
BY_FOLDER = dict(
    zip(meta.DEFAULTS, ("dr3", "dr4", "dr3_neighbourhood", "nss"), strict=True)
)


def inputs():
    cat.event()
    f = BASE / "manifest.json"
    require(
        cat.digest(f.read_bytes()) == PINS
        and cat.digest((BASE / "bulk.md").read_bytes()) == SCOPE,
        "changed data list or coverage interpretation",
    )
    pins = json.loads(f.read_bytes())
    require(
        set(BY_FOLDER) == set(pins) and meta.region(cat.DR3).startswith(REGION),
        "unknown partition",
    )
    return pins


def verify_index(key, data, ref):
    require(cat.digest(data) == ref["sha256"], "changed ESA digest list")
    lines = data.decode("ascii").splitlines()
    entries = [line.split() for line in meta.locate(key, lines)]
    require(
        len(lines) == ref["rows"]
        and len(entries) == len(ref["files"])
        and {name: h for h, name in entries} == ref["files"],
        "changed partition membership",
    )


def identify(path, expected):
    sha = sha256()
    checksum = md5()
    with path.open("rb") as f:
        for data in iter(lambda: f.read(1 << 20), b""):
            sha.update(data)
            checksum.update(data)
    require(checksum.hexdigest() == expected, "different object " + path.name)
    return dict(bytes=path.stat().st_size, sha256=sha.hexdigest())


def download(url, path, expected):
    request = Request(
        url,
        headers={
            "User-Agent": "Second-Shadow/1.0 (https://github.com/nazeeh111/Second-Shadow)"
        },
    )
    tmp = path.with_suffix(path.suffix + ".part")
    with urlopen(request, timeout=300) as source:
        require(source.status == 200, "partial reply")
        size = source.headers.get("Content-Length")
        count = 0
        with tmp.open("wb") as f:
            for part in iter(lambda: source.read(1 << 20), b""):
                count += len(part)
                require(count <= 850_000_000, "unexpectedly large product")
                f.write(part)
        require(size is None or int(size) == count, "incomplete body")
    info = identify(tmp, expected)
    require(not path.exists(), "existing product")
    tmp.rename(path)
    return info


def acquire(online=False):
    paths = {}
    files = {}
    FILES.mkdir(parents=True, exist_ok=True)
    for group, ref in inputs().items():
        name = BY_FOLDER[group]
        url = meta.PUBLIC + group
        header = FILES / (name + "-MD5SUM.txt")
        if header.is_file():
            payload = header.read_bytes()
        else:
            require(online, "missing inventory, use --fetch")
            payload = meta.small(url + "_MD5SUM.txt")
        verify_index(group, payload, ref)
        if not header.exists():
            header.write_bytes(payload)
        paths[name] = []
        for entry, h in sorted(ref["files"].items()):
            f = FILES / Path(entry).name
            if f.is_file():
                info = identify(f, h)
            else:
                require(online, "missing product, use --fetch")
                print("Reading", f.name, flush=True)
                info = download(url + entry.removeprefix("./"), f, h)
            paths[name].append(f)
            print("Verified", f.name, info["bytes"], info["sha256"], flush=True)
            files[f.name] = info
    require(len(files) == 5, "incomplete regional evidence")
    frozen = json.loads(Path(__file__).with_name("files.json").read_bytes())
    require(files == frozen, "regional products differ from first verified fetch")
    return paths, files


def nearby(row):
    return diag.separation(diag.position(row), (cat.RA, cat.DEC)) <= 180


def dr3(path):
    with gzip.open(path, "rt", encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader((v for v in stream if not v.startswith("#")), strict=True)
        header = next(reader)
        keys = cat.COMMON + cat.EXTRA["dr3"]
        require(
            len(header) == len(set(header)) and set(keys) <= set(header),
            "wrong DR3 columns",
        )
        index = {k: header.index(k) for k in keys}
        out = []
        n = 0
        for row in reader:
            if not row:
                continue
            require(len(row) == len(header), "incomplete DR3 row")
            n += 1
            if abs(float(row[index["dec"]]) - cat.DEC) > 0.051:
                continue
            record = {k: row[v] for k, v in index.items()}
            if nearby(record):
                out.append(record)
    require(n > len(out) > 0, "wrong DR3 coverage")
    print("DR3 rows", n, "in regional search", len(out), flush=True)
    return n, out


def extract(con, key, paths, where, params):
    columns = cat.query(key, [cat.DR3])[0]
    fields = ",".join('"' + v + '"' for v in columns)
    result = []
    total = 0
    for path in paths:
        rel = con.read_parquet(str(path), hive_partitioning=False)
        missing = set(columns) - set(rel.columns)
        if missing:
            print("Absent columns", key, sorted(missing), flush=True)
        require(not missing, "different catalog schema")
        rel.create_view("regional", replace=True)
        ((n,),) = con.execute("select count(*) from regional").fetchall()
        total += n
        q = "select " + fields + " from regional " + where
        records = con.execute(q, params).fetchall()
        print(key, path.name, "rows", n, "selected", len(records), flush=True)
        require(len(records) < cat.CAP, "too many matches")
        for record in records:
            row = {
                k: "" if v is None else str(v)
                for k, v in zip(columns, record, strict=True)
            }
            if key != "dr4" or nearby(row):
                result.append(row)
    return total, result


def read(paths):
    import duckdb

    data = {}
    n = {}
    n["dr3"], data["dr3"] = dr3(paths["dr3"][0])
    with duckdb.connect(":memory:", config={"threads": "2"}) as db:
        n["dr3_neighbourhood"], links = extract(
            db,
            "dr3_neighbourhood",
            paths["dr3_neighbourhood"],
            "WHERE dr3_source_id=?",
            [int(cat.DR3)],
        )
        data["dr3_neighbourhood"] = links
        n["dr4"], data["dr4"] = extract(
            db,
            "dr4",
            paths["dr4"],
            'WHERE abs("dec"-?)<0.051 AND abs(ra-?)<0.055',
            [cat.DEC, cat.RA],
        )
        ids = [int(cat.identifier(row["source_id"])) for row in links]
        require(
            0 < len(ids) < 128
            and len(ids) == len(set(ids))
            and all(
                r["dr3_source_id"] == cat.DR3
                and meta.region(r["source_id"]).startswith(REGION)
                for r in links
            ),
            "no locally linked target, withhold diagnostic",
        )
        n["nss"], data["nss"] = extract(
            db,
            "nss",
            paths["nss"],
            "WHERE source_id IN (" + ",".join("?" for _ in ids) + ")",
            ids,
        )
    info = {}
    for k, rows in data.items():
        require(n[k] > 0, "empty partition")
        for row in rows:
            cat.identifier(row["source_id"])
            if k != "dr3":
                require(
                    meta.region(row["source_id"]).startswith(REGION), "wrong region"
                )
        rows.sort(key=lambda v: v["source_id"])
        require(len({r["source_id"] for r in rows}) == len(rows), "repeated entry")
        info[k] = {
            "total": n[k],
            "selected": len(rows),
            "digest": cat.digest(cat.encode(rows)),
        }
    return data, info


def study(online=False):
    paths, files = acquire(online)
    data, info = read(paths)
    r = diag.summarize(data, info)
    return dict(
        r,
        files=files,
        method="regional_source_id_only",
        complete_cone=False,
        catalog_coverage_verified=False,
        region=REGION,
        scope=SCOPE,
        manifest=PINS,
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--check", action="store_true")
    cli.add_argument("--fetch", action="store_true")
    opts = cli.parse_args()
    summary = study(opts.fetch)
    payload = cat.encode(summary)
    print(
        "REGIONAL_SUMMARY",
        json.dumps(summary, sort_keys=True, allow_nan=False, separators=(",", ":")),
    )
    print("REGIONAL_SHA256", cat.digest(payload))
    dest = FILES / "summary.json"
    if dest.exists():
        require(dest.read_bytes() == payload, "recomputed regional result changed")
    else:
        dest.write_bytes(payload)
    if opts.check:
        require(
            (BASE / "regional.json").read_bytes() == payload,
            "different regional result",
        )
