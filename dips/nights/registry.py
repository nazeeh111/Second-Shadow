"""Cross-check the published PDS product identities with the NASA registry.

Read metadata only. A registry entry cannot replace a recording or its label.
Only validated identifiers and file descriptors enter the report.
"""

import argparse
import json
import re
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from . import labels as src

ENDPOINT = "https://pds.nasa.gov/api/search/1/products/"
PREFIX = "urn:nasa:pds:uranus_occ_"
need = src.need


def page(endpoint, fetch):
    dest = src.WORK / ("registry-" + src.seal(endpoint.encode("ascii")) + ".json")
    if dest.is_file():
        raw = dest.read_bytes()
    else:
        need(fetch, "provide a local registry snapshot or --fetch")
        req = Request(
            ENDPOINT + endpoint,
            headers={
                "Accept": "application/json",
                "User-Agent": "Second-Shadow (https://github.com/nazeeh111/Second-Shadow)",
            },
        )
        with urlopen(req, timeout=90) as res:
            dest_url = urlsplit(res.geturl())
            # The published PDS API forwards requests to its serving host.
            # Verify the scheme and namespace before accepting the response.
            print("REGISTRY-ENDPOINT", dest_url.hostname, res.status, flush=True)
            need(
                dest_url.scheme == "https"
                and (dest_url.hostname or "").endswith(".nasa.gov"),
                "unexpected registry host",
            )
            raw = res.read(18_000_001)
    need(0 < len(raw) <= 18_000_000, "registry reply too large")
    decoded = json.loads(raw)
    rows = decoded.get("data", [])
    if not rows and "id" in decoded:
        rows = [decoded]
    need(isinstance(rows, list) and rows, "missing metadata rows")
    count = decoded.get("summary", {}).get("hits", len(rows))
    if len(rows) > 1:
        print("REGISTRY-COUNT", len(rows), str(count)[:48], flush=True)
    if isinstance(count, dict):
        count = count.get("value")
    need(int(count) == len(rows), "incomplete registry page")
    src.save_or_check(dest, raw)
    return rows


def single(row, group, name):
    v = row.get("ops:" + group + "_File_Info.ops:" + name)
    if isinstance(v, list):
        if len(v) != 1:
            raise ValueError(group + " " + name + " count " + str(len(v)))
        v = v[0]
    need(v is not None, group + " missing " + name)
    return str(v)


def product(site, row):
    p = row["properties"]
    lidvid = str(row["id"])
    prefix = PREFIX + site + ":data:"
    need(
        lidvid.startswith(prefix) and re.fullmatch(r"[\w:\-\.]+", lidvid),
        "wrong logical identifier",
    )
    info = {}
    keys = set()
    for group, ext in (("Data", "tab"), ("Label", "xml")):
        name = single(p, group, "file_name")
        filename, tail = name.rsplit(".", 1)
        m = src.KEY.fullmatch(filename)
        need(m and m[1] == site and tail == ext, "global product " + name[:125])
        keys.add(filename)
        checksum = single(p, group, "md5_checksum").lower()
        length = int(single(p, group, "file_size"))
        need(
            re.fullmatch("[0-9a-f]{32}", checksum) and 0 < length <= 2_000_000_000,
            "file descriptors",
        )
        ref = urlsplit(single(p, group, "file_ref"))
        need(
            ref.hostname == "pds-rings.seti.org"
            and ref.path.endswith("/uranus_occ_" + site + "/data/global/" + name),
            "not a global product",
        )
        info[ext] = {"md5": checksum, "bytes": length}
    need(len(keys) == 1, "file pair mismatch")
    return keys.pop(), {"lidvid": lidvid, **info}


def inventory(site, fetch):
    need(site in src.SITE, "record outside plan")
    query = PREFIX + site
    bundle = page(query, fetch)
    need(len(bundle) == 1, "latest bundle")
    version = bundle[0]["id"]
    need(re.fullmatch(query + r"::\d+\.\d+", version), "bundle version")
    rows = page(version + "/members?limit=50", fetch)
    coll = [row["id"] for row in rows if row["id"].startswith(query + ":data::")]
    need(
        len(coll) == 1 and re.fullmatch(query + r":data::\d+\.\d+", coll[0]),
        "missing data collection",
    )
    members = page(coll[0] + "/members?limit=500", fetch)
    items = {}
    for row in members:
        if "counts-v-time_occult" not in str(row["id"]).lower():
            continue
        print("REGISTRY-MATCH", str(row["id"])[:150], flush=True)
        k, v = product(site, row)
        need(k not in items, "duplicate global observation")
        items[k] = v
    need(items, "global data absent in registry")
    return {
        "bundle": version,
        "collection": coll[0],
        "members": len(members),
        "products": items,
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--fetch", action="store_true")
    opt = p.parse_args()
    found = {}
    problems = []
    for site in src.SITE:
        try:
            item = inventory(site, opt.fetch)
        except (
            HTTPError,
            URLError,
            TimeoutError,
            ValueError,
            KeyError,
            TypeError,
        ) as ex:
            print(
                "REGISTRY-MISSING", site, type(ex).__name__, str(ex)[:150], flush=True
            )
            problems.append(site)
            continue
        print(
            "REGISTRY-SITE",
            site,
            json.dumps(item, sort_keys=True, separators=(",", ":")),
            flush=True,
        )
        found[site] = item
    need(not problems, "registry status unknown for " + ", ".join(problems))
    record = {"archive": "NASA PDS", "table_downloaded": False, "sites": found}
    buf = src.package(record)
    print("REGISTRY-DIGEST", src.seal(buf), flush=True)
    known = src.HERE / "registry.json"
    if known.exists():
        need(known.read_bytes() == buf, "new registry version")
    src.save_or_check(src.WORK / "registry.json", buf)


if __name__ == "__main__":
    main()
