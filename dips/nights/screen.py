"""Separate timing and geometry eligibility from photometry in a PDS recording."""

import argparse
import json
from collections import Counter
from decimal import Decimal, InvalidOperation
from itertools import pairwise
from statistics import median_low
from xml.etree import ElementTree as ET

from . import labels as src
from .match import match

WINDOW = 241_000_000
FAST = 25_000
MAX = 100_000
COLUMNS = (1, 14, 15, 7, 8)
NEED = src.need


def special(field):
    return {
        Decimal(v.text)
        for v in field.findall("{*}Special_Constants/*")
        if not v.tag.split("}")[-1].startswith("valid_") and v.text
    }


def structure(xml, key):
    info, cols = src.describe(xml, key)
    n = info["size"]
    fields = {
        int(k.findtext("{*}field_number")): k
        for k in ET.fromstring(xml).findall(".//{*}Field_Character")
    }
    require = {i: special(fields[i]) for i in COLUMNS}
    NEED(
        set(cols) == set(COLUMNS)
        and all(0 <= s.start < s.stop <= n for s in cols.values()),
        "unusable fields",
    )
    return info, cols, require


def unpack(blob, info, cols, banned):
    def value(sample, index):
        try:
            x = Decimal(sample[cols[index]].decode("ascii").strip())
        except (InvalidOperation, UnicodeError):
            return None
        if not x.is_finite() or x in banned[index]:
            return None
        if index == 1:
            x *= 1_000_000
        if index in (1, 14, 15):
            return int(x) if x == int(x) else None
        return x

    n, step, start = (info[k] for k in ("rows", "size", "offset"))
    NEED(
        n > 1 and step > 0 and start >= 0 and len(blob) == start + n * step,
        "table shape",
    )
    for off in range(start, len(blob), step):
        row = blob[off : off + step]
        # The only accessed fields are time, samples per bin, note flag and
        # two distances, even when the signal column contains invalid bytes.
        yield tuple(value(row, k) for k in COLUMNS)


def screen(rows):
    diffs = [
        b[0] - a[0] for a, b in pairwise(rows) if a[0] is not None and b[0] is not None
    ]
    NEED(diffs and (period := median_low(diffs)) > 0, "no usable nominal interval")
    width = 1 + (WINDOW + period - 1) // period
    n, tail = divmod(len(rows), width)
    reject = Counter()
    bins = Counter()
    flags = Counter()
    for _, b, f, _, _ in rows:
        bins[str(b)] += 1
        flags[str(f)] += 1
    keep = []
    for index in range(n):
        section = rows[width * index : width * (index + 1)]
        faults = set()
        dt = []
        prev = None
        for row in section:
            t, b, f, sky, ring = row
            if None in row:
                faults.add("missing")
            if b != 1:
                faults.add("bin")
            if f != 0:
                faults.add("flag")
            if sky is None or sky <= 30000:
                faults.add("sky")
            if ring is None or ring <= 55000:
                faults.add("ring")
            if t is not None and prev is not None:
                dt.append(t - prev)
            prev = t
        if len(dt) != width - 1 or min(dt) <= 0 or max(dt) > MAX:
            faults.add("interval")
        if len(dt) != width - 1 or sum(dt) < WINDOW:
            faults.add("short")
        reject.update(faults)
        if not faults:
            keep.append(
                [
                    index,
                    min(dt),
                    max(dt),
                    sum(dt),
                    "fast" if max(dt) <= FAST else "slow",
                ]
            )
    return {
        "rows": len(rows),
        "cadence_us": period,
        "min_us": min(diffs),
        "max_us": max(diffs),
        "missing_steps": len(rows) - 1 - len(diffs),
        "bins": dict(bins),
        "flags": dict(flags),
        "block_rows": width,
        "full": n,
        "tail": tail,
        "failures": dict(reject),
        "eligible": keep,
    }


def inventory():
    raw = (src.HERE / "labels.json").read_bytes()
    NEED(
        src.seal(raw)
        == "31839ebd794c3e938f65ab0ab9ccdba8f00f479677b23663075015f7037ff00e",
        "label lock differs from the verified metadata run",
    )
    known = json.loads(raw)
    match(known)
    NEED(raw == src.package(known) and known["photometry"] is False, "label structure")
    NEED(
        known["plan"] == src.seal((src.HERE / "plan.md").read_bytes()),
        "changed protocol",
    )
    NEED(
        set(known["manifests"])
        == {src.KEY.fullmatch(k)[1] for k in known["products"]}
        == set(src.SITE),
        "missing facility",
    )
    return src.seal(raw), known["products"]


def open_rows(key, record, fetch, base=src.NASA):
    label = src.get(key, "xml", record["xml"], fetch, base=base)
    NEED(
        src.label(label, key)
        == {k: v for k, v in record.items() if k not in ("tab", "xml")},
        "changed table description",
    )
    info, cols, banned = structure(label, key)
    data = src.get(
        key,
        "tab",
        record["tab"],
        fetch,
        info["offset"] + info["rows"] * info["size"],
        base=base,
    )
    return label, info, data, unpack(data, info, cols, banned)


def survey(fetch, base=src.NASA):
    pin, records = inventory()
    seen = {}
    for key, item in sorted(records.items()):
        print("TIMING-TABLE", key, item["rows"], flush=True)
        _, _, data, series = open_rows(key, item, fetch, base)
        audit = screen(list(series))
        del series
        audit["tab_sha256"] = src.seal(data)
        del data
        seen[key] = audit
        print(
            "NIGHT-MASK",
            key,
            json.dumps(audit, sort_keys=True, separators=(",", ":")),
            flush=True,
        )
    return {
        "labels_sha256": pin,
        "script_sha256": src.seal((src.HERE / "screen.py").read_bytes()),
        "field_credit": False,
        "verdict": "ABSTAIN",
        "photometry": False,
        "timing": seen,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch", action="store_true")
    parser.add_argument(
        "--opus",
        action="store_true",
        help="use the same registered products in the OPUS distribution",
    )
    args = parser.parse_args()
    base = src.NASA
    if args.opus:
        from . import opus

        NEED(args.fetch, "use --fetch with --opus")
        base = opus.resolve()
    report = survey(args.fetch, base)
    payload = src.package(report)
    dest = src.HERE / "masks.json"
    if dest.is_file():
        NEED(dest.read_bytes() == payload, "timing mask changed")
    src.save_or_check(src.WORK / "masks.json", payload)
    print("NIGHT-LOCK", src.seal(payload))


if __name__ == "__main__":
    main()
