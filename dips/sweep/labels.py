"""Independently resolve the three public descriptions of each recording.

The PDS Registry locator is diagnostic only. The requested global path
is built from the committed selection and the checksummed RMS manifest.
No sampling or photometry is performed here.
"""

import argparse
import json
import re
from xml.etree import ElementTree as ET

from dips.nights import labels as rms
from dips.nights import maskcheck, opus, ranges

from . import source as s
from .source import HERE, WORK, need, seal


def catalog():
    blob = (HERE / "registry.json").read_bytes()
    need(seal(blob) == s.REGISTRY, "unrecognized registry inventory")
    frame = s.design()
    doc = json.loads(blob)
    need(
        doc["plan"] == s.PLAN
        and doc["frame"] == s.SCOPE
        and doc["revision"] == s.FIRST
        and doc["flux_read"] is doc["field_credit"] is False
        and set(doc["sites"]) == set(frame["sites"]),
        "registry admission",
    )
    table = {}
    exceptions = []
    for site, record in doc["sites"].items():
        for key, row in record["products"].items():
            m = s.KEY.fullmatch(key)
            need(m and m[1] == site and key not in table, "misplaced table")
            if row.get("registry_path_mismatch"):
                exceptions.append(site)
            table[key] = row
    need(
        len(table) == 46
        and sum(t["tab"]["bytes"] for t in table.values()) == 10590254420
        and exceptions == ["u144_caha_123cm"] * 2,
        "collection drift",
    )
    return table


def products(blob, site):
    """Parse the exact data/global subset, skipping any duplicate browse stems."""
    need(site in s.design()["sites"], "outside frame")
    found = {}
    for line in blob.decode("utf-8").splitlines():
        if "counts-v-time_occult" not in line or not line.strip().endswith(
            (".xml", ".tab")
        ):
            continue
        checksum, path = line.strip().split(maxsplit=1)
        parts = path.lstrip("*").split("/")
        if len(parts) < 3 or parts[-3:-1] != ["data", "global"]:
            continue
        need(
            ".." not in parts
            and all(
                not k.startswith("uranus_occ_") or k == "uranus_occ_" + site
                for k in parts[:-3]
            ),
            "different bundle",
        )
        key, kind = parts[-1].rsplit(".", 1)
        m = s.KEY.fullmatch(key)
        need(
            m
            and m[1] == site
            and kind in {"tab", "xml"}
            and re.fullmatch("[a-fA-F0-9]{32}", checksum),
            "unrecognized global filename or digest",
        )
        keys = found.setdefault(key, {})
        need(kind not in keys, "duplicate global digest")
        keys[kind] = checksum.lower()
    need(
        found and all(set(t) == {"tab", "xml"} for t in found.values()),
        "missing manifest file",
    )
    return found


def agree(site, meta, manifest):
    expected = {
        k: {g: v[g]["md5"] for g in ("tab", "xml")}
        for k, v in meta.items()
        if k.startswith(site + "_")
    }
    need(expected == products(manifest, site), "manifest differs from registry")


def detach(blob, key, entry):
    need(
        len(blob) == entry["xml"]["bytes"]
        and s.digest_md5(blob) == entry["xml"]["md5"],
        "different XML version",
    )
    need(b"<!DOCTYPE" not in blob and b"<!ENTITY" not in blob, "unsupported XML markup")
    info, cols = rms.describe(blob, key)
    tree = ET.fromstring(blob)
    version = tree.findtext(".//{*}version_id")
    need(
        info["lid"] + "::" + version == entry["lidvid"],
        "logical identifier or product version",
    )
    need(not ranges.identify(blob), "unhandled bounds or scaling")
    need(
        info["rows"] > 1
        and info["size"] == 212
        and info["offset"] == 264
        and info["offset"] + info["rows"] * info["size"] == entry["tab"]["bytes"],
        "wrong file shape",
    )
    independent = maskcheck.formats(blob)
    need(
        all(independent[i][:2] == (sl.start, sl.stop) for i, sl in cols.items()),
        "timing readers disagree on columns",
    )
    layout = {}
    for col in tree.findall(".//{*}Record_Character/{*}Field_Character"):
        idx = int(col.findtext("{*}field_number"))
        if idx not in (1, 4, 7, 8, 14, 15):
            continue
        a = int(col.findtext("{*}field_location")) - 1
        b = a + int(col.findtext("{*}field_length"))
        unit = col.findtext("{*}unit", "")
        fmt = col.findtext("{*}field_format", "")
        need(
            idx not in layout
            and 0 <= a < b <= info["size"]
            and re.fullmatch(r"[A-Za-z0-9%._ +-]{0,28}", unit + fmt),
            "unsupported field",
        )
        layout[idx] = [a, b, unit, fmt]
    need(
        sorted(layout) == [1, 4, 7, 8, 14, 15]
        and all(
            i[1] <= j[0]
            for i, j in zip(
                list(layout.values())[:-1], list(layout.values())[1:], strict=True
            )
        ),
        "incomplete or overlapping columns",
    )
    return {
        "xml_sha256": seal(blob),
        "rows": info["rows"],
        "band_nm": int(s.KEY.fullmatch(key)[2]),
        "layout": [layout[k] for k in (1, 4, 7, 8, 14, 15)],
    }


def get(base, site, filename, limit, fetch):
    # Build only the fixed URLs selected by this registry and the RMS checker.
    need(
        base in (rms.NASA, *rms.MIRRORS) and site in s.design()["sites"],
        "unknown source",
    )
    if filename == site + ".txt":
        tail = (
            "checksums_uranus_occs_earthbased/manifest-checksum-uranus_occ_" + filename
        )
    else:
        m = s.KEY.fullmatch(filename.removesuffix(".xml"))
        need(filename.endswith(".xml") and m and m[1] == site, "metadata only")
        tail = "uranus_occ_" + site + "/data/global/" + filename
    path = WORK / filename
    if path.is_file():
        return path.read_bytes()
    need(fetch, "missing local metadata, use --fetch")
    return rms.download(base + tail, limit, base)


def inventory(base, fetch):
    meta = catalog()
    sites = sorted(s.design()["sites"], key=lambda v: v != "u144_caha_123cm")
    labels = {}
    records = {}
    for site in sites:
        try:
            manifest = get(base, site, site + ".txt", 12_000_000, fetch)
            agree(site, meta, manifest)
            s.save_or_check(WORK / (site + ".txt"), manifest)
            for k in products(manifest, site):
                raw = get(base, site, k + ".xml", meta[k]["xml"]["bytes"], fetch)
                labels[k] = detach(raw, k, meta[k])
                s.save_or_check(WORK / (k + ".xml"), raw)
            records[site] = seal(manifest)
        except (
            ValueError,
            OSError,
            KeyError,
            TypeError,
            ET.ParseError,
            ArithmeticError,
        ) as err:
            s.fail(site, err)
    need(
        set(labels) == set(meta) and set(records) == set(sites),
        "incomplete detached evidence",
    )
    return {
        "manifests": records,
        "products": labels,
        "plan": s.PLAN,
        "registry": s.REGISTRY,
        "table_downloaded": False,
        "field_credit": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch", action="store_true")
    options = parser.parse_args()
    base = opus.resolve() if options.fetch else rms.NASA
    s.expose("labels", inventory(base, options.fetch))


if __name__ == "__main__":
    main()
