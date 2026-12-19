"""Recover only the global, normalized time-series inventory from public products."""

import argparse
import base64
import hashlib
import json
import re
import time
import zlib
from pathlib import Path
from urllib.parse import urlsplit

from dips.nights import registry as prior
from dips.nights.labels import need, package, save_or_check, seal

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
WORK = ROOT / ".work" / "sweep"
FIRST = "7f5769ea4ba39f358536b6bb72750db7630d4532"
PLAN = "a0ac9653b96fd985fd0f576c9a6ab660c44420b486cbc8f96f52589eb3c5e786"
CHUNK = 3000
REGISTRY = "4c972013359cce4be12ae3acdb085f60bd0632ea876e2a964ebc644fa0f418f7"
SCOPE = "e61723d93705069e3955595fede34e2c529f947ff477f3d84c2be09fe7a989c7"
KEY = re.compile(
    r"(u[0-9]+[ab]?_[a-z]+_[0-9]+cm)_([0-9]+)nm_counts-v-time_occult(?:_(?:ingress|egress))?"
)
SOURCE = "https://pds-rings.seti.org/pds4/bundles/uranus_occs_earthbased/"


def design():
    buf = (HERE / "frame.json").read_bytes()
    need(
        seal(buf) == SCOPE and seal((HERE / "plan.md").read_bytes()) == PLAN,
        "changed study",
    )
    spec = json.loads(buf)
    names = spec["sites"]
    repeat = spec["overlap"]
    old = spec["excluded"]
    fresh = [x for x in names if x.split("_", 1)[0] not in repeat]
    need(
        len(set(names)) == len(names) == 32
        and len(fresh) == 17
        and len(set(names + old)) == 52
        and len({k.split("_", 1)[0] for k in fresh}) == 16
        and len(set(repeat)) == 7
        and spec["archive"] == SOURCE,
        "missing preregistered stratum",
    )
    return spec


def public_row(site, row):
    p = row["properties"]
    lid = str(row["id"])
    prefix = prior.PREFIX + site + ":data:"
    need(
        lid.startswith(prefix)
        and re.fullmatch(r"[a-zA-Z0-9:\-_.]+::[0-9]+\.[0-9]+", lid),
        "unexpected collection item",
    )
    keys = set()
    info = {"lidvid": lid}
    for group, ext in (("Data", "tab"), ("Label", "xml")):
        name = prior.single(p, group, "file_name")
        filename, tail = name.rsplit(".", 1)
        m = KEY.fullmatch(filename)
        need(
            m and m[1] == site and tail == ext,
            "unrecognized global file " + re.sub("[^a-zA-Z0-9_.-]", "?", name[:110]),
        )
        keys.add(filename)
        checksum = prior.single(p, group, "md5_checksum").lower()
        length = int(prior.single(p, group, "file_size"))
        need(
            re.fullmatch("[0-9a-f]{32}", checksum) and 0 < length <= 2_000_000_000,
            "checksum or length",
        )
        ref = urlsplit(prior.single(p, group, "file_ref"))
        normal = "/uranus_occ_" + site + "/data/global/" + name
        correct = urlsplit(SOURCE).path.rstrip("/") + normal
        misplaced = correct.replace("u144_caha_123cm/data/", "u144_caha_123cmdata/")
        if ref.hostname == "pds-rings.seti.org" and ref.path == correct:
            pass
        elif (
            ref.hostname == "pds-rings.seti.org"
            and site == "u144_caha_123cm"
            and ref.path == misplaced
        ):
            # Keep the discrepancy. Only a separately verified manifest and
            # global label establish where the bytes can be retrieved.
            info.setdefault("registry_path_mismatch", {})[ext] = ref.path
        else:
            # Report the public archive locator only. It never supplies a URL to fetch.
            locator = str(ref.hostname)
            if ref.hostname in {"pds-rings.seti.org", "opus.pds-rings.seti.org"}:
                locator += ref.path
            ref_note = re.sub("[^a-zA-Z0-9._/-]", "?", locator)[:233]
            raise ValueError("unexpected " + ext + " locator " + ref_note)
        info[ext] = {"md5": checksum, "bytes": length}
    need(len(keys) == 1, "stem mismatch")
    return keys.pop(), info


def site_metadata(site, fetch):
    need(site in design()["sites"], "out of cohort")
    prefix = prior.PREFIX + site

    def page(address):
        for i in range(3):
            try:
                return prior.page(address, fetch)
            except OSError:
                if not fetch or i == 2:
                    raise
                time.sleep(3 * 2**i)

    bundle = page(prefix)
    need(
        len(bundle) == 1 and re.fullmatch(prefix + r"::\d+\.\d+", bundle[0]["id"]),
        "bundle identity",
    )
    version = bundle[0]["id"]
    members = page(version + "/members?limit=50")
    coll = [v["id"] for v in members if v["id"].startswith(prefix + ":data::")]
    need(
        len(coll) == 1 and re.fullmatch(prefix + r":data::\d+\.\d+", coll[0]),
        "data identity",
    )
    rows = page(coll[0] + "/members?limit=500")
    products = {}
    for row in rows:
        if "counts-v-time_occult" not in row["id"].casefold():
            continue
        key, entry = public_row(site, row)
        need(key not in products, "duplicate observation")
        products[key] = entry
    need(products, "no global products")
    return {
        "bundle": version,
        "collection": coll[0],
        "members": len(rows),
        "products": products,
    }


def expose(kind, record):
    """Publish only the structured derivative, with length, digest and numbered pieces."""
    buf = package(record)
    if kind == "registry":
        need(seal(buf) == REGISTRY, "different PDS metadata than first complete job")
    save_or_check(WORK / (kind + ".json"), buf)
    locked = HERE / (kind + ".json")
    if locked.is_file():
        need(locked.read_bytes() == buf, "different " + kind)
    encoded = base64.b64encode(zlib.compress(buf, 9)).decode("ascii")
    print(
        f"::notice title=Sweep {kind}::summary {len(buf)} {len(encoded)} {seal(buf)}",
        flush=True,
    )
    for i in range(0, len(encoded), CHUNK):
        print(
            f"::notice title=Sweep {kind}::part {i} {encoded[i : i + CHUNK]}",
            flush=True,
        )


def fail(site, e):
    tag = str(e) if type(e) is ValueError else type(e).__name__
    # Never copy provider HTML, response headers or network diagnostics.
    tag = re.sub("[^a-zA-Z0-9.,_/ -]", "?", tag)[:290]
    print(f"::error title=Sweep data unavailable::{site} {tag}", flush=True)


def registry(fetch):
    rows = {}
    # Check the disputed reference before making unrelated requests.
    first = "u144_caha_123cm"
    for site in sorted(design()["sites"], key=lambda s: s != first):
        try:
            rows[site] = site_metadata(site, fetch)
        except (ValueError, OSError, KeyError, IndexError, TypeError) as e:
            fail(site, e)
            if site == first:
                break
    need(set(rows) == set(design()["sites"]), "partial selection")
    return {
        "archive": "NASA PDS",
        "frame": SCOPE,
        "plan": PLAN,
        "revision": FIRST,
        "flux_read": False,
        "field_credit": False,
        "sites": rows,
    }


def digest_md5(buf):
    # PDS publishes historical file IDs with MD5. All later pins use SHA-256.
    return hashlib.md5(buf, usedforsecurity=False).hexdigest()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch", action="store_true")
    args = parser.parse_args()
    expose("registry", registry(args.fetch))
