"""Locate the target's public Gaia bulk partitions. No source rows at this stage."""

from hashlib import sha256
import re
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from xml.etree import ElementTree as ET
from .catalog import DR3, require, WORK, event

PUBLIC = "https://cdn.gea.esac.esa.int/Gaia/"
STORAGE = "https://gaia-dr4.eu-1.cdn77-storage.com/"
BULK_PARENTS = ("gdr3/", "gdr4/", "gdr4/Cross_match/", "gdr4/Non-single_stars/")
DEFAULTS = (
    "gdr3/gaia_source/",
    "gdr4/GaiaSource/",
    "gdr4/Cross_match/Dr3Neighbourhood/",
    "gdr4/Non-single_stars/NssMultiplicity/",
)


def region(identifier):
    tile = int(identifier) >> 35
    value = f"{tile >> 24:X}"
    for k in range(11, -1, -1):
        value += str((tile >> (2 * k)) & 3)
    return value


def small(url, cap=8_000_000):
    req = Request(
        url,
        headers={
            "User-Agent": "Second-Shadow/1.0 (https://github.com/nazeeh111/Second-Shadow)"
        },
    )
    with urlopen(req, timeout=75) as r:
        require(r.status == 200, "unexpected metadata status")
        content = r.read(cap + 1)
    require(
        0 < len(content) <= cap and b"<html" not in content[:300].lower(),
        "missing or incomplete metadata",
    )
    return content


def children(key):
    require(
        key in BULK_PARENTS or re.fullmatch(r"gdr[34]/[A-Za-z0-9_-]+/", key),
        "unexpected grouping",
    )
    raw = small(
        STORAGE + "?" + urlencode(dict(prefix="Gaia/" + key, delimiter="/"), safe="/")
    )
    root = ET.fromstring(raw)
    require(
        root.tag.split("}")[-1] == "ListBucketResult"
        and root.findtext("{*}IsTruncated", "false") == "false",
        "incomplete metadata listing",
    )
    entries = [
        v.text.removeprefix("Gaia/")
        for v in root.findall("{*}CommonPrefixes/{*}Prefix")
    ]
    require(
        all(v.startswith(key) and re.fullmatch("[A-Za-z0-9_/-]+", v) for v in entries),
        "invalid product prefix",
    )
    return entries


def locate(key, rows):
    value = region(DR3)
    result = []
    if key.startswith("gdr3/"):
        for row in rows:
            pair = re.search(r"GaiaSource_(\d+)-(\d+)\.csv\.gz", row)
            if pair and int(pair[1]) <= int(DR3) >> 43 <= int(pair[2]):
                result.append(row)
    else:
        for row in rows:
            region_name = re.search(r"(?:region=|_)([0-9AB][0-3]{2,6})(?=/|_)", row)
            if region_name and value.startswith(region_name[1]):
                result.append(row)
    return result


def main():
    event()
    require(region(DR3) == "5313020302013", "incorrect region")
    print("Level 8", int(DR3) >> 43, "nested", region(DR3))
    groups = set(DEFAULTS)

    def action(label, fn):
        try:
            return fn()
        except (HTTPError, URLError, TimeoutError, ValueError, ET.ParseError) as exc:
            print(
                "Unusable metadata",
                label,
                type(exc).__name__,
                getattr(exc, "code", None),
                flush=True,
            )
            return None

    sizes = action("size", lambda: small(PUBLIC + "gdr4/_catalogue_sizes.txt"))
    if sizes:
        print("Size catalog", len(sizes), sha256(sizes).hexdigest())
        for row in sizes.decode(errors="replace").splitlines():
            if re.search("gaia_?source|dr3_?neigh|nss_?multipl", row, re.I):
                print("Table", row[:140])
    for parent in BULK_PARENTS:
        linked = action(parent, lambda: children(parent))
        if not linked:
            continue
        print(
            "Public folders",
            parent,
            len(linked),
            [
                f
                for f in linked
                if parent == "gdr4/"
                or re.search(r"(gaia_?source|dr3|multi|neigh)", f, re.I)
            ],
            flush=True,
        )
        for key in linked:
            if re.search(
                r"/(gaia_?source|dr3_?neighbourhood|nss_?multiplicity)/$", key, re.I
            ):
                groups.add(key)
    verified = 0
    for key in sorted(groups):
        for suffix in ("_MD5SUM.txt", "_MD5SUM"):
            payload = action(key + suffix, lambda: small(PUBLIC + key + suffix))
            if not payload:
                continue
            lines = payload.decode().splitlines()
            rows = [
                s
                for s in lines
                if re.fullmatch(r"[a-zA-Z0-9_./= *-]+", s)
                and re.search(r"\b[a-fA-F0-9]{32}\b", s)
            ]
            if not rows:
                continue
            target = locate(key, rows)
            print(
                "Manifest",
                key,
                suffix,
                len(lines),
                len(rows),
                sha256(payload).hexdigest(),
                "pattern",
                rows[0][:155],
                "matches",
                len(target),
                flush=True,
            )
            for match in target[:12]:
                print("REGIONAL_FILE", key, match[:215], flush=True)
            verified += 1
            break
    require(verified, "unavailable bulk lists")


if __name__ == "__main__":
    main()
