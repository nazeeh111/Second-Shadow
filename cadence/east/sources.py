"""Locate verified Gaia products for DR3 3376075917951396096. No observer queries."""

import argparse
import json
import re
from pathlib import Path
from urllib.request import Request, urlopen

from field import catalog as cat
from field import manifest as m
from field import pair_index, regional
from field.catalog import require

from .. import followup

HOME = Path(__file__).resolve().parent
ROOT = HOME.parents[1]
PUBLIC = "https://gaiamoons.imcce.fr/occ.php?p=111934"
STAR = "3376075917951396096"
REGION = "5312310131211"
PLAN = "c0a65d288f2937d62624ce0a8b797b01c72c6b51f3c5614a5e7d29a17d318c7d"
REV = "5b0d929b1297ef5ef10dd794b7628fb4704fce4d"
CACHE = ROOT / ".work" / "east"
PAIRPIN = "fe91b25903c8d4aa30ba4a8fced8c351e5ffc3837508c826f6f6e589b5fbfa2e"
INVENTORY = HOME / "files.json"


def inputs():
    require(cat.digest((HOME / "plan.md").read_bytes()) == PLAN, "East Asia protocol")
    raw = followup.pinned("cadence/targets.json")["gm30"]
    chart = followup.pinned("cadence/chart.json")["gm30"]
    require(
        raw["star"] == STAR
        and m.region(STAR) == REGION
        and raw["url"] == chart["page"] == PUBLIC
        and chart["table"] == raw["reference"] == "2026-12-30T15:57:13Z"
        and chart["printed"] == "2026-12-30T15:57:13.0Z",
        "wrong event",
    )
    return {**raw, **chart}, followup.pinned("event.json")


def verify_page(raw):
    target, prior = inputs()
    return followup.verify_values(
        raw, target, prior, "111934", r"(?:wed\. )?30 dec\. 2026 15:57:13"
    )


def request(url, limit):
    q = Request(
        url, headers={"User-Agent": "Second-Shadow/1.0 (public forecast audit)"}
    )
    with urlopen(q, timeout=75) as r:
        require(r.status == 200 and r.url == url, "wrong host or unavailable input")
        data = r.read(limit + 1)
        require(0 < len(data) <= limit, "empty or oversized response")
        return data


def catalogue():
    data = regional.inputs()
    pairs = (cat.HERE / "pair-files.json").read_bytes()
    require(cat.digest(pairs) == PAIRPIN, "different pair index")
    pair = json.loads(pairs)
    require(
        set(pair) == {pair_index.PARENT + s + "/" for s in pair_index.LABELS},
        "catalogue groups",
    )
    return {**data, **pair}


def selected(folder, lines):
    wanted = int(STAR) >> 43
    table = folder.split("/")[-2]
    out = {}
    for line in lines:
        md, name = line.split()
        if folder == m.DEFAULTS[0]:
            rec = re.fullmatch(r"(?:\./)?GaiaSource_(\d+)-(\d+)\.csv\.gz", name)
            if not rec or not int(rec[1]) <= wanted <= int(rec[2]):
                continue
        else:
            rec = re.fullmatch(
                r"(?:\./)?data/region=([0-9AB][0-3]{2,6})/sector_(\d+)/"
                + table
                + r"_\1_\2_\d+\.parquet",
                name,
            )
            if not rec or not REGION.startswith(rec[1]):
                continue
        require(
            re.fullmatch(r"[a-f0-9]{32}", md) and name not in out, "object identity"
        )
        out[name] = md
    require(0 < len(out) <= 12, "check partition count")
    return out


def obtain(folder, name, group, online):
    path = folder / name
    require(not path.is_symlink(), "linked object")
    if path.is_file():
        return path.read_bytes()
    require(online, "local object missing")
    data = m.small(m.PUBLIC + group + "_MD5SUM.txt")
    return data


def listing(online=False):
    inputs()
    sources = catalogue()
    CACHE.mkdir(exist_ok=True, parents=True)
    result = {}
    for folder, identity in sorted(sources.items()):
        name = folder.split("/")[-2] + "-MD5SUM.txt"
        raw = obtain(CACHE, name, folder, online)
        require(cat.digest(raw) == identity["sha256"], "new upstream index " + name)
        lines = raw.decode("ascii").splitlines()
        require(len(lines) == identity["rows"], "source table length")
        refs = selected(folder, lines)
        if not (CACHE / name).exists():
            with (CACHE / name).open("xb") as file:
                file.write(raw)
        result[folder] = {**identity, "files": refs}
    return result


def products(entries, online):
    roots = {}
    description = {}
    for base, group in entries.items():
        label = regional.BY_FOLDER.get(base, base.split("/")[-2])
        files = []
        for obj, digest in sorted(group["files"].items()):
            name = Path(obj).name
            target = CACHE / name
            require(
                name not in description and not target.is_symlink(), "ambiguous object"
            )
            if target.is_file():
                detail = regional.identify(target, digest)
            else:
                require(
                    online and not target.with_suffix(target.suffix + ".part").exists(),
                    "missing or partial file",
                )
                detail = regional.download(
                    m.PUBLIC + base + obj.removeprefix("./"), target, digest
                )
            print("Object", name, detail["bytes"], detail["sha256"], flush=True)
            description[name] = detail
            files.append(target)
        roots[label] = files
    return roots, description


def release(files, live):
    inputs()
    data = json.loads(INVENTORY.read_bytes())
    require(sha256_cat(data) == files, "changed East Asia records")
    if live:
        fresh = listing(True)
        require(fresh == data["partitions"], "changed file list")
    paths, meta = products(data["partitions"], live)
    require(data["products"] == meta, "product identity")
    return paths


def sha256_cat(doc):
    return cat.digest(cat.encode(doc))


def forecast_page():
    ref, _ = inputs()
    raw = request(PUBLIC, 4000000)
    page = verify_page(raw)
    png = request(ref["chart"], 16000000)
    require(
        png.startswith(b"\x89PNG\r\n\x1a\n")
        and png.endswith(b"IEND\xaeB" + b"\x60\x82"),
        "invalid chart",
    )
    width, height = [int.from_bytes(png[x : x + 4], "big") for x in (16, 20)]
    require(400 <= width <= 9000 and 400 <= height <= 9000, "chart dimensions")
    return {
        "page_sha256": page,
        "chart_sha256": cat.digest(png),
        "pixels": [width, height],
        "event": 111934,
        "star": STAR,
        "plan": PLAN,
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--fetch", action="store_true")
    cli.add_argument("--manifest", action="store_true")
    args = cli.parse_args()
    inputs()
    if args.fetch:
        report = forecast_page()
        print(
            "::notice title=EastChart::"
            + json.dumps(report, sort_keys=True, separators=(",", ":")),
            flush=True,
        )
    if args.manifest:
        groups = listing(args.fetch)
        print(
            "EastPartitions",
            json.dumps(groups, sort_keys=True, separators=(",", ":")),
            flush=True,
        )
        paths, inventory = products(groups, args.fetch)
        info = {"partitions": groups, "products": inventory}
        print(
            "EastFiles",
            json.dumps(info, sort_keys=True, separators=(",", ":")),
            flush=True,
        )
        print("::notice title=EastInventory::" + sha256_cat(info), flush=True)
        if INVENTORY.is_file():
            require(
                cat.encode(info) == INVENTORY.read_bytes(), "different archived list"
            )
    elif not args.fetch:
        print("Checked chart references locally. No current prediction check.")
