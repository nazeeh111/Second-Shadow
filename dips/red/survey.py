"""Inventory near-infrared PDS timings and quality without parsing a single flux."""

import argparse
from collections import Counter
from decimal import Decimal
from hashlib import md5, sha256
import json
from math import isfinite
from pathlib import Path
import re
from urllib.request import Request, urlopen
from xml.etree import ElementTree as ET

HERE = Path(__file__).resolve().parent
WORK = HERE.parents[1] / ".work/red"
BASE = "https://pds-rings.seti.org/pds4/bundles/uranus_occs_earthbased/uranus_occ_"
WINDOW = 241_000_000
LIMIT = 25_000
COLUMNS = {
    1: "Observed Event Time",
    7: "Sky-plane Radius",
    8: "Ring Radius",
    14: "Number Of Samples Per Bin",
    15: "Note Flag",
}


def need(ok, why):
    if not ok:
        raise ValueError(why)


def raw(key, kind, pin, fetch, length=None):
    match = re.fullmatch(
        r"(u\d+_[a-z]+_\d+cm)_(880|890)nm_counts-v-time_occult(?:_(?:ingress|egress))?",
        key,
    )
    need(match and kind in ("tab", "xml"), "invalid public product")
    f = WORK / (key + "." + kind)
    size = length if kind == "tab" else 120_000
    need(
        type(size) is int and 0 < size <= 2_000_000_000,
        "unsupported length " + str(size),
    )
    if f.is_file():
        data = f.read_bytes()
    else:
        need(fetch, "use a verified PDS copy or --fetch")
        request = Request(
            BASE + match[1] + "/data/global/" + f.name,
            headers={
                "User-Agent": "Second-Shadow/1.0 (https://github.com/nazeeh111/Second-Shadow)"
            },
        )
        with urlopen(request, timeout=300) as stream:
            data = stream.read(size + 1)
    need(
        0 < len(data) <= size and (kind == "xml" or len(data) == size),
        f"wrong PDS length {f.name} received {len(data)} expected {size}",
    )
    actual = md5(data, usedforsecurity=False).hexdigest()
    need(actual == pin, f"wrong PDS checksum {f.name} received {actual} expected {pin}")
    if not f.is_file():
        f.parent.mkdir(parents=True, exist_ok=True)
        with f.open("xb") as out:
            out.write(data)
    return data


def describe(blob, key):
    root = ET.fromstring(blob)
    need(root.findtext(".//{*}File/{*}file_name") == key + ".tab", "file identity")
    (table,) = root.findall(".//{*}Table_Character")
    fields = {}
    for item in table.findall(".//{*}Field_Character"):
        idx = int(item.findtext("{*}field_number"))
        name = item.findtext("{*}name")
        start = int(item.findtext("{*}field_location")) - 1
        length = int(item.findtext("{*}field_length"))
        need(idx not in fields and start >= 0 and length > 0, "invalid label")
        fields[idx] = (name, start, start + length)
    size = int(table.findtext(".//{*}record_length"))
    for index, expected in COLUMNS.items():
        name, a, b = fields[index]
        need(
            name.casefold() == expected.casefold() and a < b <= size,
            "column mismatch " + str(index) + " " + name,
        )
    info = dict(
        lid=root.findtext(".//{*}logical_identifier"),
        rows=int(table.findtext("{*}records")),
        offset=int(table.findtext("{*}offset")),
        size=size,
    )
    return info, {i: slice(*fields[i][1:]) for i in COLUMNS}


def rows(data, info, cols):
    n = info["rows"]
    size = info["size"]
    offset = info["offset"]
    need(
        size * n + offset == len(data) and n > 1 and offset >= 0, "bad table dimensions"
    )
    for pos in range(offset, len(data), size):
        record = data[pos : pos + size]
        tm = Decimal(record[cols[1]].decode("ascii").strip()) * 1_000_000
        need(tm == int(tm), "sub-microsecond tags")
        yield (
            int(tm),
            int(record[cols[14]]),
            int(record[cols[15]]),
            float(record[cols[7]]),
            float(record[cols[8]]),
        )


def reason(row, previous=None):
    t, num, flag, sky, ring = row
    issues = set()
    if num != 1:
        issues.add("bin")
    if flag:
        issues.add("flag1" if flag == 1 else "flag_other")
    if not (isfinite(sky) and sky > 30000):
        issues.add("sky")
    if not (isfinite(ring) and ring > 55000):
        issues.add("ring")
    if previous is not None and not 0 < t - previous <= LIMIT:
        issues.add("interval")
    return issues


def screen(series):
    need(len(series) > 1, "empty recording")
    diffs = sorted(b[0] - a[0] for a, b in zip(series, series[1:]))
    step = diffs[(len(diffs) - 1) // 2]
    need(step > 0, "nonpositive lower median")
    length = 1 + (WINDOW + step - 1) // step
    full, tail = divmod(len(series), length)
    good, loose, failed = [], [], Counter()
    for i in range(full):
        block = series[i * length : (i + 1) * length]
        problems = set()
        last = None
        for row in block:
            problems.update(reason(row, last))
            last = row[0]
        if last - block[0][0] < WINDOW:
            problems.add("short")
        failed.update(problems)
        if not problems:
            good.append(i)
        if not (problems - {"flag1"}):
            loose.append(i)
    return dict(
        cadence_us=step,
        dt_min_us=min(diffs),
        dt_max_us=max(diffs),
        gaps=sum(not 0 < d <= LIMIT for d in diffs),
        block=length,
        flags=dict(Counter(str(v[2]) for v in series)),
        sample_bins=dict(Counter(str(v[1]) for v in series)),
        full=full,
        tail=tail,
        failed=dict(failed),
        eligible=good,
        allow_flag1=loose,
    )


def encode(x):
    return (json.dumps(x, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def survey(fetch):
    products = (HERE / "products.json").read_bytes()
    inputs = json.loads(products)
    need(len(inputs) == 8, "missing products")
    report = {}
    for key, pins in sorted(inputs.items()):
        print("Checking", key, flush=True)
        xml = raw(key, "xml", pins["xml"], fetch)
        info, cols = describe(xml, key)
        length = info["offset"] + info["rows"] * info["size"]
        print("Label records", info["rows"], "bytes", length, flush=True)
        data = raw(key, "tab", pins["tab"], fetch, length)
        rec = dict(
            **info,
            xml_sha256=sha256(xml).hexdigest(),
            tab_sha256=sha256(data).hexdigest(),
            **screen(list(rows(data, info, cols))),
        )
        print(
            "SURVEY",
            key,
            json.dumps(rec, sort_keys=True, separators=(",", ":")),
            flush=True,
        )
        report[key] = rec
    return dict(
        products_sha256=sha256(products).hexdigest(),
        plan_sha256=sha256((HERE / "plan.md").read_bytes()).hexdigest(),
        field_credit=False,
        exclusion="ABSTAIN",
        records=report,
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--fetch", action="store_true")
    cli.add_argument("--check", action="store_true")
    args = cli.parse_args()
    result = encode(survey(args.fetch))
    print("Complete survey", sha256(result).hexdigest())
    dest = WORK / "survey.json"
    if dest.exists() or args.check:
        need(
            result == (HERE / "survey.json" if args.check else dest).read_bytes(),
            "survey drift",
        )
    if not dest.exists():
        dest.write_bytes(result)
