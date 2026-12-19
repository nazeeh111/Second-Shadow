"""Complete membership at all four timing-only commits. No photometry."""

import argparse
import json
from collections import Counter

from dips.nights.maskcheck import membership

from . import source as s
from . import timegate
from .source import need, seal

TIMING = "4aeb57ca0869f8178088a38e7fb2ce7f79e66911"
PARTS = {
    "a": "33b69a4fd8f1bf447bbee5bbb0a84f02b6e2653e21e77b01c1ba2a614a1494e8",
    "b": "2f026df4a7535c90d8d2d2a0e94a7dce9c26f296be2b878a66b439d7121f92ef",
    "c": "dafada55c2b14ea5539c8ae8c0ef3cca88d205d9cef3f4a38f4359d47bbb6778",
    "d": "c2466bbd4ca539bfefafeb0348a5c2267db52f44e116ead5be9dc58fe51b57a1",
}


def census():
    info = timegate.read_labels()["products"]
    groups = timegate.groups()
    need(set(PARTS) == set(groups), "incomplete support")
    data = {}
    for group in groups:
        file = s.HERE / ("times-" + group + ".json")
        buf = file.read_bytes()
        need(seal(buf) == PARTS[group], "different mask")
        doc = json.loads(buf)
        tables = doc["tables"]
        need(
            doc["frame"] == s.SCOPE
            and doc["labels"] == timegate.LABELS
            and doc["registry"] == s.REGISTRY
            and doc["plan"] == s.PLAN
            and doc["field_credit"] is doc["flux_parsed"] is False
            and doc["group"] == group
            and set(tables) == set(groups[group])
            and data.keys().isdisjoint(tables),
            "partial time panel",
        )
        for name, record in tables.items():
            membership(record)
            need(
                record["rows"] == info[name]["rows"]
                and all(type(q) is int and q > 0 for q in record["failures"].values()),
                "invalid input counts",
            )
            need(
                set(record["failures"])
                <= {"sky", "ring", "interval", "short", "missing", "flag", "bin"},
                "new screening decision",
            )
        data.update(tables)
    need(set(data) == set(info), "missing recording")
    return data


def stratum(key):
    return "repeat" if key.split("_", 1)[0] in REPEATS else "primary"


REPEATS = frozenset(s.design()["overlap"])


def chosen(record):
    return [v for v in record["eligible"] if v[-1] == "fast"]


def digest_frame(data):
    result = {}
    for group in ("primary", "repeat", "all"):
        events = set()
        sites = set()
        fast_events = set()
        fast_sites = set()
        counts = Counter()
        invalid = Counter()
        for key, v in data.items():
            if group != "all" and stratum(key) != group:
                continue
            site = s.KEY.fullmatch(key)[1]
            event = key.split("_", 1)[0]
            sites.add(site)
            events.add(event)
            fast = len(chosen(v))
            if fast:
                fast_events.add(event)
                fast_sites.add(site)
            counts.update(
                {
                    "files": 1,
                    "fast_files": int(fast > 0),
                    "rows": v["rows"],
                    "blocks": v["full"],
                    "tail_rows": v["tail"],
                    "rejected": v["full"] - len(v["eligible"]),
                    "slow": len(v["eligible"]) - fast,
                    "fast": fast,
                    "fast_rows": v["block_rows"] * fast,
                }
            )
            invalid.update(v["failures"])
        counts.update(
            {
                "observations": len(sites),
                "identifiers": len(events),
                "fast_observations": len(fast_sites),
                "fast_identifiers": len(fast_events),
            }
        )
        result[group] = {
            "counts": dict(counts),
            "overlapping_fault_counts": dict(invalid),
            "identifiers": sorted(fast_events),
        }
    for k, v in result["all"]["counts"].items():
        need(
            v == sum(result[g]["counts"][k] for g in ("primary", "repeat")), "partition"
        )
    return {
        "summary": result,
        "timing_revision": TIMING,
        "masks": PARTS,
        "approved": False,
        "field": "ABSTAIN",
        "photometry_used": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save", action="store_true")
    opts = parser.parse_args()
    data = digest_frame(census())
    stored = s.HERE / "cohort.json"
    if opts.save:
        s.save_or_check(stored, s.package(data))
    need(stored.read_bytes() == s.package(data), "cohort changed")
    for label, row in data["summary"].items():
        print(label, row["counts"], row["identifiers"])
    print("ABSTAIN", seal(stored.read_bytes()))


if __name__ == "__main__":
    main()
