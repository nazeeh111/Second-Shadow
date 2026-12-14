"""Bind the third identifier and locate the relevant pre-consolidation products."""

import json
import re

from . import catalog as cat
from . import manifest as meta
from .catalog import require

PAIRS = "32321e131e74f8041bea04cbe818c87bf803fc2393e6f028cc436e0abddd9fa0"
LABELS = ("AllSourceMatch", "GaiaSourceEnvironment", "AllSourceAstrometry")


def previous():
    body = (cat.HERE / "associations.json").read_bytes()
    require(cat.digest(body) == PAIRS, "different pair result")
    return json.loads(body)


def lookup():
    previous()
    inventory = {}
    for parent in ("gdr4/All-source/", "gdr4/Source_environment/", "gdr4/Cross_match/"):
        keys = meta.children(parent)
        print("Group", parent, keys, flush=True)
        for folder in keys:
            if folder.split("/")[-2] not in LABELS:
                continue
            raw = meta.small(meta.PUBLIC + folder + "_MD5SUM.txt")
            rows = raw.decode("ascii").splitlines()
            chosen = meta.locate(folder, rows)
            print(
                folder, "rows", len(rows), "selected", len(chosen), rows[0], flush=True
            )
            files = {}
            for record in chosen:
                h, p = record.split()
                require(
                    re.fullmatch(r"[a-f0-9]{32}", h)
                    and re.fullmatch(
                        r"(?:\./)?data/region=[0-9AB][0-3]{2,6}/sector_\d+/\w+\.parquet",
                        p,
                    )
                    and p not in files,
                    "unexpected partition",
                )
                files[p] = h
            inventory[folder] = {
                "files": files,
                "rows": len(rows),
                "sha256": cat.digest(raw),
            }
    print(
        "ENV_INDEX",
        json.dumps(inventory, sort_keys=True, separators=(",", ":")),
        flush=True,
    )
    require(
        len(inventory) == 3 and all(d["files"] for d in inventory.values()),
        "incomplete environment check",
    )


if __name__ == "__main__":
    lookup()
