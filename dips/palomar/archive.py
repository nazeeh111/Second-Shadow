"""Verify and inventory a single open PDS ground record before inspecting any flux."""

import argparse
import hashlib
import json
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from collections import Counter
from decimal import Decimal
from pathlib import Path

HERE = Path(__file__).resolve().parent
WORK = HERE.parents[1] / ".work" / "palomar"
PRODUCT = "u0201_palomar_508cm_2200nm_counts-v-time_occult"
URL = (
    "https://pds-rings.seti.org/pds4/bundles/uranus_occs_earthbased/"
    "uranus_occ_u0201_palomar_508cm/data/global/" + PRODUCT
)
CHECKS = {
    "xml": "6c535470fba5800b587f8c1adc43a37f",
    "tab": "89b822079431821e8e4f4cb7e8517c77",
}


def need(ok, message):
    if not ok:
        raise ValueError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def obtain(suffix, fetch):
    dest = WORK / (PRODUCT + "." + suffix)
    limit = {"xml": 100_000, "tab": 175_000_000}[suffix]
    if dest.is_file():
        blob = dest.read_bytes()
    else:
        need(fetch, "supply PDS files locally or pass --fetch")
        req = urllib.request.Request(
            URL + "." + suffix,
            headers={
                "User-Agent": "Second-Shadow/1.0 (stellar photometry study, https://github.com/nazeeh111/Second-Shadow)"
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=90) as stream:
                blob = stream.read(limit + 1)
        except urllib.error.HTTPError as exc:
            raise RuntimeError(
                f"The public archive returned HTTP {exc.code} for the {suffix} file. "
                f"Use a permitted PDS copy with MD5 {CHECKS[suffix]} in {dest}."
            ) from None
    need(
        1 <= len(blob) <= limit
        and hashlib.md5(blob, usedforsecurity=False).hexdigest() == CHECKS[suffix],
        "PDS manifest mismatch " + suffix,
    )
    WORK.mkdir(parents=True, exist_ok=True)
    if not dest.exists():
        with dest.open("xb") as out:
            out.write(blob)
    return blob


def fields(xml):
    root = ET.fromstring(xml)
    (table,) = root.findall(".//{*}Table_Character")
    defs = {}
    for item in table.findall(".//{*}Field_Character"):
        index = int(item.findtext("{*}field_number"))
        name = item.findtext("{*}name")
        pos = int(item.findtext("{*}field_location")) - 1
        size = int(item.findtext("{*}field_length"))
        need(index not in defs and pos >= 0 and size > 0, "invalid field")
        defs[index] = (name, pos, pos + size)
    need(sorted(defs) == list(range(1, 16)), "unexpected data fields")
    info = {
        "lid": root.findtext(".//{*}logical_identifier"),
        "version": root.findtext(".//{*}version_id"),
        "rows": int(table.findtext("{*}records")),
        "offset": int(table.findtext("{*}offset")),
        "size": int(table.findtext(".//{*}record_length")),
        "fields": {str(i): list(v) for i, v in defs.items()},
    }
    need(root.findtext(".//{*}File/{*}file_name") == PRODUCT + ".tab", "wrong product")
    need(all(p <= info["size"] for _, _, p in defs.values()), "field too long")
    return info


def inspect(info, data):
    """Use only the time, geometry and quality columns to form the block mask."""
    offset, n, size = info["offset"], info["rows"], info["size"]
    need(offset + n * size == len(data) and n > 1, "size mismatch")
    columns = {int(k): slice(a, b) for k, (_, a, b) in info["fields"].items()}
    first = Decimal(data[offset : offset + size][columns[1]].strip().decode("ascii"))
    last = Decimal(data[-size:][columns[1]].strip().decode("ascii"))
    us = round((last - first) * 1_000_000 / (n - 1))
    need(0 < us <= 1_200_000, "invalid sample interval")
    block = round(241_000_000 / us)
    full, leftover = divmod(n, block)
    counts, flags, samples, spacings = Counter(), Counter(), Counter(), Counter()
    problems = [set() for _ in range(full + 1)]
    prior = None
    for j in range(n):
        pos = offset + j * size
        row = data[pos : pos + size]
        need(row.endswith(b"\r\n"), "record delimiter")
        t = Decimal(row[columns[1]].strip().decode("ascii"))
        flag = int(row[columns[15]])
        sampled = int(row[columns[14]])
        flags[flag] += 1
        samples[sampled] += 1
        reasons = set()
        if prior is not None:
            elapsed = (t - prior) * 1_000_000
            spacings[round(elapsed)] += 1
            if elapsed <= 0 or abs(elapsed - us) > 1:
                reasons.add("spacing")
        prior = t
        if flag not in (0, 1):
            reasons.add("flag")
        if sampled <= 0:
            reasons.add("empty")
        if not float(row[columns[7]]) > 30_000:
            reasons.add("sky_distance")
        if not float(row[columns[8]]) > 55_000:
            reasons.add("ring_distance")
        counts.update(reasons)
        problems[j // block].update(reasons)
    return {
        "cadence_us": us,
        "duration_us": round((last - first) * 1_000_000),
        "first_time_s": str(first),
        "last_time_s": str(last),
        "intervals_us": dict(sorted(spacings.items())),
        "flags": dict(sorted(flags.items())),
        "samples_per_bin": dict(sorted(samples.items())),
        "reasons_per_row": dict(counts),
        "block_length": block,
        "complete": full,
        "tail": leftover,
        "reasons_per_block": dict(Counter(k for v in problems[:full] for k in v)),
        "eligible": [i for i in range(full) if not problems[i]],
    }


def inventory(fetch=False):
    xml = obtain("xml", fetch)
    info = fields(xml)
    print("PDS label", json.dumps(info, sort_keys=True), flush=True)
    tab = obtain("tab", fetch)
    report = {
        "label": info,
        "xml_sha256": digest(xml),
        "tab_sha256": digest(tab),
        "plan_sha256": digest((HERE / "plan.md").read_bytes()),
        "field_credit": False,
        "windows": inspect(info, tab),
    }
    return report, tab


def save(name, result, check):
    content = (
        json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n"
    ).encode()
    path = WORK / name
    if path.exists():
        need(
            path.read_bytes() == content,
            "local record changed. Preserve it before a separate run",
        )
    else:
        with path.open("xb") as out:
            out.write(content)
    print(name, digest(content), flush=True)
    if check:
        need((HERE / name).read_bytes() == content, "published record differs")
    return content


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--fetch", action="store_true")
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    result, _ = inventory(args.fetch)
    print(save("inventory.json", result, args.check).decode())
