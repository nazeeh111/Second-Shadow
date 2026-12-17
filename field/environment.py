"""Compare Gaia consolidation layers by ID. Retain the earlier numerical forecasts."""

import argparse
import json
from math import hypot, isfinite, radians
from pathlib import Path

from . import catalog as cat
from . import environment_index as ix
from . import manifest, pairs, regional
from . import recheck as c
from .catalog import require

INVENTORY = "0dc862c74eb8683439ba88b2bb991aaa98531294a3922c624435e6869e144864"
PLAN = "9304a6234f75eb56e21a9819dfadea0b1be3a7fd9114e442d89c4f2ab9c45bbf"
COORDS = "ref_epoch ra dec pmra pmdec".split()
FIELDS = {
    "GaiaSourceEnvironment": [
        "source_id",
        "parent_source_id",
        "matched",
        "matched_to_parent",
        "parent_env_flag",
        "astrometric_duplicate_source_id",
        "phot_g_mean_mag",
        *COORDS,
    ],
    "AllSourceMatch": ["source_id", "sea_source_id", "cf_source_id"],
    "AllSourceAstrometry": [
        "source_id",
        "quality_flag",
        "spurious_class",
        "unreliable_astrometry",
        "in_gaia_source",
        *COORDS,
    ],
}


def inventory():
    f = cat.HERE / "environment-files.json"
    require(
        cat.digest(f.read_bytes()) == INVENTORY
        and cat.digest((cat.HERE / "environment-plan.md").read_bytes()) == PLAN,
        "changed scope",
    )
    d = json.loads(f.read_bytes())
    require(
        set(FIELDS) == set(ix.LABELS) == {key.split("/")[-2] for key in d},
        "unknown table",
    )
    return d


def acquire(online):
    files = {}
    handles = {}
    for key, info in inventory().items():
        name = key.split("/")[-2]
        url = manifest.PUBLIC + key
        index = regional.FILES / (name + "-MD5SUM.txt")
        if not index.is_file():
            require(online, "missing environment metadata")
            data = manifest.small(url + "_MD5SUM.txt")
            regional.verify_index(key, data, info)
            index.write_bytes(data)
        regional.verify_index(key, index.read_bytes(), info)
        handles[name] = []
        for src, h in sorted(info["files"].items()):
            file = regional.FILES / Path(src).name
            if not file.exists():
                require(online, "missing environment data")
                regional.download(url + src.removeprefix("./"), file, h)
            files[file.name] = regional.identify(file, h)
            print(
                "Verified",
                file.name,
                files[file.name]["bytes"],
                files[file.name]["sha256"],
                flush=True,
            )
            handles[name].append(file)
    require(len(files) == 4, "missing partitions")
    return handles, files


def query(db, paths, table, keys, ids, fields=None):
    columns = fields or FIELDS[table]
    require(
        set(keys) <= set(columns)
        and 0 < len(ids) <= 32
        and all(type(v) is int and 0 < v < 2**63 for v in ids),
        "identifier query",
    )
    text = ",".join('"' + k + '"' for k in columns)
    clause = " OR ".join(k + " IN (" + ",".join("?" for _ in ids) + ")" for k in keys)
    data = []
    counts = 0
    for file in paths:
        view = db.read_parquet(str(file), hive_partitioning=False)
        absent = set(columns) - set(view.columns)
        if absent:
            print("Absent", table, sorted(absent), flush=True)
        require(not absent, "source schema")
        view.create_view("current_table", replace=True)
        ((count,),) = db.execute("SELECT COUNT(*) FROM current_table").fetchall()
        counts += count
        rows = db.execute(
            "SELECT " + text + " FROM current_table WHERE " + clause,
            list(ids) * len(keys),
        ).fetchall()
        require(len(rows) < 100, "unexpected number of matches")
        for row in rows:
            d = dict(zip(columns, row, strict=True))
            require(any(d[k] in ids for k in keys), "unlinked row")
            data.append(d)
    data.sort(key=lambda v: cat.encode(v))
    print("Verified table", table, "total", counts, "matched", len(data), flush=True)
    return data, {
        "total": counts,
        "matches": len(data),
        "digest": cat.digest(cat.encode(data)),
    }


def additional(db, paths, files, ids, table):
    ns, nsmeta = query(
        db,
        paths["nss"],
        "multiplicity",
        ["source_id"],
        ids,
        ["source_id", "related_sources"],
    )
    op, opmeta = query(
        db,
        [files["OpticalPair"]],
        "optical",
        ["source_id", "source_id_secondary"],
        ids,
        ["source_id", "source_id_secondary", "separation"],
    )
    (n,) = ns
    (o,) = op
    (third,) = n["related_sources"]
    peer = o["source_id_secondary"]
    require(
        n["source_id"] == o["source_id"] == ids[0]
        and third not in ids
        and peer not in ids,
        "different source roles",
    )
    require(type(third) is int and type(peer) is int, "non-integer neighbour")
    main = {int(r["source_id"]): r for r in table}
    record = {
        "membership": nsmeta,
        "optical": opmeta,
        "same_id": peer == third,
        "listed_in_dr4_tile": third in main,
        "both_in_dr4_tile": third in main and peer in main,
    }
    if peer in main:
        value = c.angle(c.point(main[ids[0]]), c.point(main[peer])) * 1000
        record.update(
            optical_catalog_mas=round(value, 3),
            optical_distance_difference_mas=round(abs(o["separation"] - value), 3),
            optical_same_nearest_mas=round(value) == round(o["separation"]),
        )
    return record, sorted(set([third, peer]))


def comparison(row, source):
    q = cat.event()
    east_north = c.axes()[0]
    km = radians(1 / 3_600_000) * 149597870.7 * q["distance_au"]
    result = {"complete_linear_fit": False}
    if not any(row[k] is None for k in COORDS):
        xy = c.projection(row)
        require(all(isfinite(x) for x in xy), "unknown motion")
        result.update(
            complete_linear_fit=True,
            cross_scale_km=round(c.dot(east_north, xy) * km, 4),
        )
        if source is not None:
            z = c.projection(source)
            result["linear_disagreement_mas"] = round(
                hypot(xy[0] - z[0], xy[1] - z[1]), 5
            )
            result["cross_disagreement_km"] = round(
                c.dot(east_north, (xy[0] - z[0], xy[1] - z[1])) * km, 4
            )
    return result


def analyze(db, handles, data, ids, other):
    base = ids + other
    names = pairs.refnames(ids)
    names.update({s: f"additional_{i + 1}" for i, s in enumerate(other)})
    index = {int(r["source_id"]): r for r in data}

    def label(x):
        return None if x is None else names.get(x, "unassigned")

    joins, jinfo = query(
        db,
        handles["AllSourceMatch"],
        "AllSourceMatch",
        ["source_id", "sea_source_id"],
        base,
    )
    forward = {
        r["sea_source_id"]: r["source_id"]
        for r in joins
        if r["sea_source_id"] is not None
    }
    require(
        len(forward) == sum(r["sea_source_id"] is not None for r in joins),
        "many-to-one match, review",
    )
    for r in joins:
        a, b = r["source_id"], r["sea_source_id"]
        if a in names and b and b not in names:
            names[b] = names[a] + "_sea"
        if b in names and a and a not in names:
            names[a] = names[b] + "_agis"
    match_summary = [
        {
            "main": label(r["source_id"]),
            "environment": label(r["sea_source_id"]),
            "crowded_match": bool(r["cf_source_id"]),
        }
        for r in joins
    ]
    sea, sinfo = query(
        db,
        handles["GaiaSourceEnvironment"],
        "GaiaSourceEnvironment",
        ["source_id", "parent_source_id"],
        sorted(names),
    )
    scenarios = []
    for r in sea:
        u = r["source_id"]
        star = index.get(u, index.get(forward.get(u)))
        scenarios.append(
            {
                "component": label(u),
                "parent": label(r["parent_source_id"]),
                "matched": r["matched"],
                "parent_match_code": r["matched_to_parent"],
                "environment_code": r["parent_env_flag"],
                "has_duplicate": bool(r["astrometric_duplicate_source_id"]),
                "comparison": comparison(r, star),
                "g_diff_mag": None
                if star is None
                or r["phot_g_mean_mag"] is None
                or cat.number(star["phot_g_mean_mag"]) is None
                else round(r["phot_g_mean_mag"] - float(star["phot_g_mean_mag"]), 5),
            }
        )
    ast, ainfo = query(
        db,
        handles["AllSourceAstrometry"],
        "AllSourceAstrometry",
        ["source_id"],
        sorted(names),
    )
    alternatives = []
    for r in ast:
        u = r["source_id"]
        alternatives.append(
            {
                "source": label(u),
                "quality_code": r["quality_flag"],
                "spurious_code": r["spurious_class"],
                "unreliable": r["unreliable_astrometry"],
                "in_main": r["in_gaia_source"],
                "comparison": comparison(r, index.get(u)),
            }
        )
    return {
        "inputs": {"matches": jinfo, "imaging": sinfo, "astrometry": ainfo},
        "joins": match_summary,
        "image_components": scenarios,
        "astrometry": alternatives,
    }


def collect(online=False):
    import duckdb

    previous = ix.previous()
    paths, files = regional.acquire(online)
    pairs_files, products = pairs.acquire(online)
    require(
        products == previous["files"] and files == c.load()["files"],
        "changed partition",
    )
    handles, records = acquire(online)
    data, stat = regional.read(paths)
    require(stat == c.load()["inputs"], "different regional rows")
    ids = pairs.candidates(data)
    with duckdb.connect(":memory:", config={"threads": "2"}) as db:
        assoc, extra = additional(db, paths, pairs_files, ids, data["dr4"])
        print("Third identifier agrees", assoc["same_id"], flush=True)
        layers = analyze(db, handles, data["dr4"], ids, extra)
    return {
        "plan": PLAN,
        "pair_comparison": ix.PAIRS,
        "manifest": INVENTORY,
        "products": records,
        "field_credit": False,
        "path_update": False,
        "action": "ABSTAIN",
        "association": assoc,
        **layers,
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--fetch", action="store_true")
    args = cli.parse_args()
    d = collect(args.fetch)
    encoded = cat.encode(d)
    print(
        "ENV_SUMMARY",
        json.dumps(d, sort_keys=True, allow_nan=False, separators=(",", ":")),
    )
    print("ENV_SHA256", cat.digest(encoded))
    for target in [regional.FILES / "environment.json", cat.HERE / "environment.json"]:
        if target.exists():
            require(target.read_bytes() == encoded, "environment check changed")
        elif target.parent == regional.FILES:
            target.write_bytes(encoded)
