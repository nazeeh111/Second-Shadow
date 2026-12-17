"""Independent audit of the ground mask. This module has no signal reader."""

import argparse
import hashlib
import json
import re
from collections import Counter
from decimal import Decimal, InvalidOperation
from itertools import pairwise
from pathlib import Path
from xml.etree import ElementTree as ET

HERE = Path(__file__).resolve().parent
WORK = HERE.parents[1] / ".work/nights"
PINS = {
    "plan.md": "62f40f9640d340e03a40b7fd7562ffa5ff35125d29583be3c1dfd10732e7b4c5",
    "registry.json": "17097e61377946ba99a389d1b31cd28f847a550861ca5c3c4b7a147bb2960a58",
    "labels.json": "31839ebd794c3e938f65ab0ab9ccdba8f00f479677b23663075015f7037ff00e",
    "masks.json": "7af6ac62a0ab7b95c1b63bfdad5aab493529906a6652d395409cd8ddbcc517f0",
}
US = 241_000_000
FIVE = {
    "observed event time": 1,
    "sky-plane radius": 7,
    "ring radius": 8,
    "number of samples per bin": 14,
    "note flag": 15,
}


def require(test, reason):
    if not test:
        raise ValueError(reason)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def membership(row):
    count, width, interval = row["rows"], row["block_rows"], row["cadence_us"]
    require(interval > 0 and width == 2 + (US - 1) // interval, "nominal window length")
    full, tail = divmod(count, width)
    require((full, tail) == (row["full"], row["tail"]), "incomplete blocks")
    for name in ("bins", "flags"):
        require(sum(row[name].values()) == count, "metadata totals")
    eligible = {}
    for index, lo, hi, span, grade in row["eligible"]:
        require(
            0 <= index < full and index not in eligible, "duplicate or partial window"
        )
        require(0 < lo <= hi <= 100_000 and span >= US, "duration or clock gap")
        require(lo * (width - 1) <= span <= hi * (width - 1), "impossible time span")
        require(grade == ("fast" if hi <= 25_000 else "slow"), "wrong grade")
        eligible[index] = grade
    require(list(eligible) == sorted(eligible), "window order changed")
    failures = row["failures"].values()
    require(
        max(failures, default=0) <= full - len(eligible) <= sum(failures),
        "failure tally",
    )
    require(re.fullmatch("[0-9a-f]{64}", row["tab_sha256"]), "table pin")
    return eligible


def inventory():
    for name, seal in PINS.items():
        require(sha((HERE / name).read_bytes()) == seal, "changed " + name)
    report = json.loads((HERE / "masks.json").read_bytes())
    require(
        report["photometry"] is False
        and report["field_credit"] is False
        and report["verdict"] == "ABSTAIN",
        "invalid scope",
    )
    require(
        report["labels_sha256"] == PINS["labels.json"]
        and report["script_sha256"] == sha((HERE / "screen.py").read_bytes()),
        "changed timing screen",
    )
    labels = json.loads((HERE / "labels.json").read_bytes())
    require(
        labels["plan"] == PINS["plan.md"] and labels["photometry"] is False,
        "changed labels",
    )
    manifest = json.loads((HERE / "registry.json").read_bytes())["sites"]
    registry = {k: v for site in manifest.values() for k, v in site["products"].items()}
    labels = labels["products"]
    masks = report["timing"]
    require(
        masks.keys() == labels.keys() == registry.keys() and len(masks) == 11,
        "source membership",
    )
    for name, record in masks.items():
        membership(record)
        spec = labels[name]
        require(
            spec["lid"] + "::" + spec["version"] == registry[name]["lidvid"],
            "wrong version",
        )
        require(
            spec["rows"] == record["rows"]
            and spec["size"] == 212
            and spec["offset"] == 264
            and 264 + 212 * record["rows"] == registry[name]["tab"]["bytes"],
            "shape mismatch",
        )
        for suffix in ("xml", "tab"):
            require(spec[suffix] == registry[name][suffix]["md5"], "registry mismatch")
    total = (
        sum(v["rows"] for v in masks.values()),
        sum(v["full"] for v in masks.values()),
        sum(len(v["eligible"]) for v in masks.values()),
        sum(v["block_rows"] * len(v["eligible"]) for v in masks.values()),
    )
    require(total == (12858324, 434, 87, 3080875), "screen totals")
    selected = [k for k in sorted(masks) if masks[k]["eligible"]]
    require(
        len(selected) == len({s.split("_")[0] for s in selected}) == 6
        and all(v[-1] == "fast" for m in masks.values() for v in m["eligible"]),
        "eligible frame",
    )
    return masks, labels


def formats(xml):
    fields = {}
    for col in ET.fromstring(xml).findall(".//{*}Record_Character/{*}Field_Character"):
        title = col.findtext("{*}name").casefold()
        if title not in FIVE:
            continue
        index = int(col.findtext("{*}field_number"))
        require(index == FIVE[title] and index not in fields, "wrong label index")
        off = int(col.findtext("{*}field_location")) - 1
        end = off + int(col.findtext("{*}field_length"))
        require(0 <= off < end <= 212, "column outside row")
        blocked = {
            Decimal(el.text)
            for el in col.findall("{*}Special_Constants/*")
            if not el.tag.split("}")[-1].startswith("valid_") and el.text
        }
        fields[index] = (off, end, blocked)
    require(set(fields) == set(FIVE.values()), "incomplete time fields")
    return fields


def histogram_median(times):
    hist = Counter(b - a for a, b in pairwise(times) if a is not None and b is not None)
    rank = (hist.total() + 1) // 2
    for val in sorted(hist):
        rank -= hist[val]
        if rank <= 0:
            return val, min(hist), max(hist), len(times) - 1 - hist.total()
    raise ValueError("no adjacent timestamps")


def reconstruct(key, spec):
    xml = (WORK / (key + ".xml")).read_bytes()
    require(sha(xml) == spec["xml_sha256"], "wrong XML")
    fields = formats(xml)
    data = (WORK / (key + ".tab")).read_bytes()
    require(
        len(data) == 264 + 212 * spec["rows"]
        and hashlib.md5(data, usedforsecurity=False).hexdigest() == spec["tab"],
        "wrong table",
    )

    def value(pos, col):
        start, stop, blocked = fields[col]
        try:
            v = Decimal(data[pos + start : pos + stop].decode("ascii"))
        except (InvalidOperation, UnicodeError):
            return None
        if not v.is_finite() or v in blocked:
            return None
        if col in (7, 8):
            return v
        if col == 1:
            v = v.scaleb(6)
        return int(v) if v == v.to_integral_value() else None

    positions = range(264, len(data), 212)
    times = [value(pos, 1) for pos in positions]
    nominal, minimum, maximum, missing = histogram_median(times)
    require(nominal > 0, "invalid cadence")
    width = 2 + (US - 1) // nominal
    full, tail = divmod(len(positions), width)
    bins, flags, failed = Counter(), Counter(), Counter()
    keep = []
    for j, offset in enumerate(range(0, len(positions), width)):
        part = times[offset : offset + width]
        codes = set()
        for pos in positions[offset : offset + width]:
            sky, ring, n, f = (value(pos, i) for i in (7, 8, 14, 15))
            bins[str(n)] += 1
            flags[str(f)] += 1
            if None in (sky, ring, n, f):
                codes.add("missing")
            if n != 1:
                codes.add("bin")
            if f != 0:
                codes.add("flag")
            if sky is None or sky <= 30_000:
                codes.add("sky")
            if ring is None or ring <= 55_000:
                codes.add("ring")
        if j >= full:
            continue
        if None in part:
            codes.update(("missing", "interval", "short"))
        else:
            deltas = [x - y for y, x in pairwise(part)]
            if min(deltas) <= 0 or max(deltas) > 100_000:
                codes.add("interval")
            if part[-1] - part[0] < US:
                codes.add("short")
            if not codes:
                keep.append(
                    [
                        j,
                        min(deltas),
                        max(deltas),
                        part[-1] - part[0],
                        "slow" if max(deltas) > 25_000 else "fast",
                    ]
                )
        failed.update(codes)
    return {
        "rows": len(positions),
        "cadence_us": nominal,
        "min_us": minimum,
        "max_us": maximum,
        "missing_steps": missing,
        "bins": dict(bins),
        "flags": dict(flags),
        "block_rows": width,
        "full": full,
        "tail": tail,
        "failures": dict(failed),
        "eligible": keep,
        "tab_sha256": sha(data),
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--raw",
        action="store_true",
        help="recompute all metadata on the original tables",
    )
    raw = p.parse_args().raw
    masks, labels = inventory()
    for key, v in sorted(masks.items()):
        if raw:
            require(
                reconstruct(key, labels[key]) == v, "different time mask for " + key
            )
        print(key, len(v["eligible"]), "of", v["full"], flush=True)
    print(
        "Recomputed" if raw else "Verified saved",
        "timing inventory. 87 of 434 blocks at six events. No field credit.",
    )


if __name__ == "__main__":
    main()
