"""Read the public indexes for resolved and chance-alignment fits."""

import json
import re
from . import catalog as cat, manifest as meta
from .catalog import require

PARENT = "gdr4/Non-single_stars/"
LABELS = ("NssResolvedPair", "NssResolvedPairSupp", "OpticalPair")
BASE = "6f77c6c4e3a680206188f26f6a319bb570a297e94098ae04e40c037f4cdfda3f"


def list_sources():
    require(
        cat.digest((cat.HERE / "regional.json").read_bytes()) == BASE, "region changed"
    )
    cat.event()
    children = meta.children(PARENT)
    print("NSS groups", children, flush=True)
    out = {}
    for label in LABELS:
        key = PARENT + label + "/"
        if key not in children:
            print("Missing", label)
            continue
        raw = meta.small(meta.PUBLIC + key + "_MD5SUM.txt")
        rows = raw.decode("ascii").splitlines()
        found = meta.locate(key, rows)
        print("Index", label, len(rows), len(found), rows[0], flush=True)
        files = {}
        for line in found:
            md5, name = line.split()
            require(
                re.fullmatch("[a-f0-9]{32}", md5)
                and re.fullmatch(
                    r"(?:\./)?data/region=[0-9AB][0-3]{2,6}/sector_\d+/"
                    + label
                    + r"_\w+\.parquet",
                    name,
                )
                and name not in files,
                "invalid product",
            )
            files[name] = md5
        out[key] = {"sha256": cat.digest(raw), "rows": len(rows), "files": files}
    print("PAIR_INDEX", json.dumps(out, sort_keys=True, separators=(",", ":")))
    require(
        len(out) == 3 and all(d["files"] for d in out.values()),
        "incomplete partition listing",
    )


if __name__ == "__main__":
    list_sources()
