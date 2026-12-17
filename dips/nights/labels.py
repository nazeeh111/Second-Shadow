"""Read the ten selected NASA checksum manifests and labels, never the signals."""

import argparse
import hashlib
import json
import re
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from xml.etree import ElementTree as ET

from dips.red.survey import describe, need

HERE = Path(__file__).resolve().parent
WORK = HERE.parents[1] / ".work/nights"
NASA = "https://pds-rings.seti.org/pds4/bundles/uranus_occs_earthbased/"
MIRRORS = tuple(
    "https://opus.pds-rings.seti.org/" + prefix + "/bundles/uranus_occs_earthbased/"
    for prefix in ("pds4", "pds4-holdings", "holdings")
)
SITE = (
    "u11_ctio_400cm",
    "u12_ctio_400cm",
    "u16_palomar_508cm",
    "u23_ctio_400cm",
    "u25_ctio_400cm",
    "u25_palomar_508cm",
    "u36_ctio_400cm",
    "u103_palomar_508cm",
    "u138_palomar_508cm",
    "u9539_ctio_400cm",
)
KEY = re.compile(
    r"(u[0-9]+_(?:ctio_400cm|palomar_508cm))_([0-9]+)nm_counts-v-time_occult(?:_(?:ingress|egress))?"
)


def seal(blob):
    return hashlib.sha256(blob).hexdigest()


def package(records):
    return (json.dumps(records, indent=2, sort_keys=True) + "\n").encode("ascii")


def save_or_check(path, raw):
    if path.exists():
        need(path.read_bytes() == raw, "existing file differs " + path.name)
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as f:
            f.write(raw)


def download(url, max_bytes, base=NASA):
    need(
        base in (NASA, *MIRRORS) and url.startswith(base) and ".." not in url,
        "unexpected address",
    )
    req = Request(
        url,
        headers={
            "User-Agent": "Second-Shadow/1.0 (https://github.com/nazeeh111/Second-Shadow)"
        },
    )
    for attempt in range(3):
        try:
            with urlopen(req, timeout=210) as f:
                need(f.geturl().startswith(base), "unexpected redirect")
                blob = f.read(max_bytes + 1)
                need(0 < len(blob) <= max_bytes, "length limit")
                return blob
        except (HTTPError, URLError, TimeoutError):
            if attempt == 2:
                raise
            time.sleep(2**attempt)
    raise OSError("no response")


def get(key, kind, pin, fetch, length=None, *, base=NASA):
    parsed = KEY.fullmatch(key)
    need(parsed and parsed[1] in SITE and kind in ("tab", "xml"), "unexpected product")
    need(re.fullmatch("[a-f0-9]{32}", pin), "bad checksum")
    file = WORK / (key + "." + kind)
    if kind == "xml":
        limit = 240_000
    else:
        need(type(length) is int and 0 < length <= 2_000_000_000, "size of time series")
        limit = length
    if file.is_file():
        data = file.read_bytes()
    else:
        need(fetch, "supply verified local copy or use --fetch")
        data = download(
            base + "uranus_occ_" + parsed[1] + "/data/global/" + file.name, limit, base
        )
    need(
        0 < len(data) <= limit and (kind == "xml" or len(data) == length),
        "wrong length " + file.name,
    )
    need(
        hashlib.md5(data, usedforsecurity=False).hexdigest() == pin,
        "PDS checksum " + file.name,
    )
    if not file.exists():
        save_or_check(file, data)
    return data


def names(text, site):
    need(site in SITE, "unknown observation")
    out = {}
    groups = {}
    for line in text.splitlines():
        s = line.strip()
        if "counts-v-time_occult" not in s or not s.endswith((".tab", ".xml")):
            continue
        # File stems can recur in the browse and data collections. Only a
        # table or detached label immediately inside data/global is a product.
        fields = s.split(maxsplit=1)
        need(len(fields) == 2, "checksum line")
        parts = fields[1].lstrip("*").split("/")
        if len(parts) < 3 or parts[-2] != "global":
            continue
        if re.fullmatch("[A-Za-z0-9_.-]{1,40}", parts[-3]):
            groups[parts[-3]] = groups.get(parts[-3], 0) + 1
        if parts[-3] != "data":
            continue
        need(
            ".." not in parts
            and all(
                not p.startswith("uranus_occ_") or p == "uranus_occ_" + site
                for p in parts[:-3]
            ),
            "unexpected bundle path",
        )
        key, kind = parts[-1].rsplit(".", 1)
        match = KEY.fullmatch(key)
        need(match and match[1] == site, "unrecognized global table " + key)
        checksum = s.split()[0].lower()
        need(re.fullmatch("[0-9a-f]{32}", checksum), "PDS checksum spelling")
        files = out.setdefault(key, {})
        need(kind not in files, "duplicate data/global product " + key + "." + kind)
        files[kind] = checksum
    if groups:
        print("CENSUS-FOLDERS", site, sorted(groups.items()), flush=True)
    need(
        out and all(set(k) == {"tab", "xml"} for k in out.values()),
        "incomplete manifest for " + site,
    )
    return out


def label(blob, key):
    info, columns = describe(blob, key)
    root = ET.fromstring(blob)
    fields = root.findall(
        ".//{*}Table_Character/{*}Record_Character/{*}Field_Character"
    )
    need(len(fields) >= 15 and len(columns) == 5, "fields")
    col = next(k for k in fields if k.findtext("{*}field_number") == "4")
    need(col.findtext("{*}name").lower() == "normalized signal", "wrong signal field")
    return {
        **info,
        "xml_sha256": seal(blob),
        "version": root.findtext(".//{*}version_id"),
        "band_nm": int(KEY.fullmatch(key)[2]),
    }


def collect(fetch, base=NASA):
    logs = {}
    products = {}
    for site in SITE:
        path = WORK / (site + ".txt")
        if path.exists():
            blob = path.read_bytes()
        else:
            need(fetch, "supply checksum manifests or use --fetch")
            blob = download(
                base
                + "checksums_uranus_occs_earthbased/manifest-checksum-uranus_occ_"
                + site
                + ".txt",
                12_000_000,
                base,
            )
        files = names(blob.decode("utf-8"), site)
        save_or_check(path, blob)
        logs[site] = seal(blob)
        print("CENSUS-MANIFEST", site, logs[site], flush=True)
        for k, pins in sorted(files.items()):
            xml = get(k, "xml", pins["xml"], fetch, base=base)
            products[k] = {**label(xml, k), **pins}
            print(
                "CENSUS-XML",
                k,
                json.dumps(products[k], sort_keys=True, separators=(",", ":")),
                flush=True,
            )
    return {
        "manifests": logs,
        "products": products,
        "plan": seal((HERE / "plan.md").read_bytes()),
        "photometry": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch", action="store_true")
    parser.add_argument(
        "--opus",
        action="store_true",
        help="check the official OPUS distribution of the same PDS products",
    )
    cli = parser.parse_args()
    base = NASA
    if cli.opus:
        from . import opus

        need(cli.fetch, "use --fetch with --opus")
        base = opus.resolve()
        opus.detached(base)
    report = collect(cli.fetch, base)
    raw = package(report)
    locked = HERE / "labels.json"
    if locked.is_file():
        need(raw == locked.read_bytes(), "new label inventory")
    save_or_check(WORK / "labels.json", raw)
    print("CENSUS-LOCK", len(report["products"]), seal(raw))


if __name__ == "__main__":
    main()
