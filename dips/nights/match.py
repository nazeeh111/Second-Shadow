"""Match NASA registry and RMS file descriptors without looking at any flux."""

import argparse
import json
import re

from . import labels as src

REGISTRY = "17097e61377946ba99a389d1b31cd28f847a550861ca5c3c4b7a147bb2960a58"
PLAN = "62f40f9640d340e03a40b7fd7562ffa5ff35125d29583be3c1dfd10732e7b4c5"
need = src.need


def published():
    raw = (src.HERE / "registry.json").read_bytes()
    need(
        src.seal(raw) == REGISTRY
        and src.seal((src.HERE / "plan.md").read_bytes()) == PLAN,
        "new registration",
    )
    obj = json.loads(raw)
    need(
        obj["table_downloaded"] is False and set(obj["sites"]) == set(src.SITE),
        "source set",
    )
    wanted = {}
    for facility, site in obj["sites"].items():
        scope = "urn:nasa:pds:uranus_occ_" + facility
        need(
            site["bundle"] == scope + "::1.0"
            and site["collection"] == scope + ":data::1.0",
            "wrong version",
        )
        for name, entry in site["products"].items():
            match = src.KEY.fullmatch(name)
            need(
                match and match[1] == facility and match[2] == "2200",
                "wrong global product",
            )
            need(
                name not in wanted
                and entry["lidvid"]
                == scope + ":data:" + name[len(facility) + 1 :] + "::1.0",
                "duplicate or different record",
            )
            for key in ("xml", "tab"):
                metadata = entry[key]
                need(
                    re.fullmatch("[a-f0-9]{32}", metadata["md5"])
                    and metadata["bytes"] > 0,
                    "malformed descriptor",
                )
            wanted[name] = entry
    need(
        len(wanted) == 11
        and sum(x["tab"]["bytes"] for x in wanted.values()) == 2725967592,
        "registry coverage",
    )
    return wanted


def match(doc):
    expected = published()
    need(
        doc["plan"] == PLAN
        and doc["photometry"] is False
        and set(doc["manifests"]) == set(src.SITE),
        "changed plan",
    )
    need(set(doc["products"]) == set(expected), "missing or extra recording")
    for key, record in doc["products"].items():
        req = expected[key]
        need(
            record["lid"] + "::" + record["version"] == req["lidvid"],
            "identifier disagreement",
        )
        for ext in ("xml", "tab"):
            need(record[ext] == req[ext]["md5"], "file digests differ")
        need(
            record["size"] * record["rows"] + record["offset"] == req["tab"]["bytes"],
            "table size",
        )
        need(record["band_nm"] == 2200, "wrong filter")
        need(re.fullmatch("[0-9a-f]{64}", record["xml_sha256"]), "missing XML pin")
    return len(expected)


def verify_files(doc):
    count = match(doc)
    source = published()
    for k in doc["products"]:
        b = src.get(k, "xml", source[k]["xml"]["md5"], False)
        need(
            len(b) == source[k]["xml"]["bytes"]
            and src.label(b, k)
            == {x: v for x, v in doc["products"][k].items() if x not in ("xml", "tab")},
            "altered detached label",
        )
    return count


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--rms", action="store_true")
    if cli.parse_args().rms:
        total = verify_files(json.loads((src.WORK / "labels.json").read_bytes()))
        print(total, "global tables verified against two published metadata sources")
    else:
        print(
            len(published()),
            "registered products. Registry metadata carries no recording credit.",
        )
