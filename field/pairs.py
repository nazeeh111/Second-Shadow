"""Check the Gaia pair tables using both linked integer identifiers. No raw exports."""

import argparse
import json
from decimal import Decimal
from math import cos, hypot, isfinite, radians, sin
from pathlib import Path

from . import catalog as cat
from . import manifest, regional
from . import pair_index as ix
from . import recheck as calc
from .catalog import require

PINS = "fe91b25903c8d4aa30ba4a8fced8c351e5ffc3837508c826f6f6e589b5fbfa2e"
PLAN = "eb3d4e015f1008df92e8c88751ceefd9b1bb81373a782f6c3c90af6da96baa5d"


def acquire(online=False):
    meta = cat.HERE / "pair-files.json"
    require(
        cat.digest(meta.read_bytes()) == PINS
        and cat.digest((cat.HERE / "pair-plan.md").read_bytes()) == PLAN,
        "changed follow-up",
    )
    handles = {}
    files = {}
    refs = json.loads(meta.read_bytes())
    require(set(refs) == {ix.PARENT + k + "/" for k in ix.LABELS}, "pair inventory")
    for label in ix.LABELS:
        group = ix.PARENT + label + "/"
        entry = refs[group]
        endpoint = manifest.PUBLIC + group
        path = regional.FILES / (label + "-MD5SUM.txt")
        if not path.exists():
            require(online, "missing pair index")
            data = manifest.small(endpoint + "_MD5SUM.txt")
            regional.verify_index(group, data, entry)
            path.write_bytes(data)
        regional.verify_index(group, path.read_bytes(), entry)
        (key,) = entry["files"]
        file = regional.FILES / Path(key).name
        if not file.exists():
            require(online, "missing product")
            regional.download(
                endpoint + key.removeprefix("./"), file, entry["files"][key]
            )
        files[file.name] = regional.identify(file, entry["files"][key])
        handles[label] = file
        print(
            "Verified",
            file.name,
            files[file.name]["bytes"],
            files[file.name]["sha256"],
            flush=True,
        )
    return handles, files


def scales(x, y):
    """Absolute component scales for a stellar vector in mas. No shadow prediction."""
    v = cat.event()
    k = radians(1 / 3_600_000) * 149597870.7 * v["distance_au"]
    cross, along = calc.axes()
    values = [
        hypot(x, y),
        abs(calc.dot(cross, (x, y))) * k,
        abs(calc.dot(along, (x, y))) * k / abs(v["speed_kms"]),
    ]
    require(all(isfinite(t) for t in values), "incomplete projection")
    return {
        key: round(v, 4)
        for key, v in zip(
            ("separation_mas", "cross_km", "absolute_seconds"), values, strict=True
        )
    }


def candidates(records):
    rows = records["dr3_neighbourhood"]
    first = [int(r["source_id"]) for r in rows if cat.bit(r["probable_match"]) is True]
    rest = sorted(
        int(r["source_id"]) for r in rows if cat.bit(r["probable_match"]) is not True
    )
    require(
        len(first) == 1 and len(rest) == 1 and first != rest, "association set changed"
    )
    return first + rest


def stellar(rows, ids):
    g = {int(r["source_id"]): r for r in rows}
    a, b = [g[k] for k in ids]
    require(a["ref_epoch"] == b["ref_epoch"], "different epochs")
    pos = calc.tangent(calc.point(b), calc.point(a))
    x, y = (b - a for a, b in zip(calc.projection(a), calc.projection(b), strict=True))
    mag1, mag2 = [cat.number(r["phot_g_mean_mag"]) for r in (a, b)]
    require(mag1 is not None and mag2 is not None, "missing G")
    q = 10 ** ((mag1 - mag2) * 0.4)
    require(q > 0 and isfinite(q), "bad flux")
    return {
        "catalog_epoch": scales(*pos),
        "linear_at_event": scales(x, y),
        "g_ratio": round(q, 6),
        "other_star_light_fraction": round(q / (1 + q), 6),
        "probable_star_light_fraction": round(1 / (1 + q), 6),
        "quality": [
            {
                "astrometry_origin": r["astrometry_origin"],
                "unreliable_motion": cat.bit(r["unreliable_astrometry"]),
                "unreliable_g": cat.bit(r["unreliable_g_photometry"]),
            }
            for r in (a, b)
        ],
    }


def refnames(ids):
    return dict(zip(ids, ("probable", "other"), strict=True))


def related(db, file, ids):
    view = db.read_parquet(str(file), hive_partitioning=False)
    view.create_view("connections", replace=True)
    query = "SELECT source_id,number_of_pairs,related_sources FROM connections WHERE source_id IN (?,?) ORDER BY source_id"
    records = db.execute(query, ids).fetchall()
    names = refnames(ids)
    out = []
    for source, n, rels in records:
        require(
            type(source) is int and type(n) is int and n >= 1, "bad source relation"
        )
        require(
            isinstance(rels, (tuple, list)) and all(type(q) is int for q in rels),
            "unsupported membership",
        )
        others = [int(cat.identifier(str(v))) for v in rels]
        out.append(
            {
                "source": names[source],
                "pair_count": n,
                "relations": len(others),
                "other_candidate_in_list": ids[1 - ids.index(source)] in others,
                "additional_ids": sum(i not in names for i in others),
                "self_reference": source in others,
                "rows_digest": cat.digest(cat.encode(others)),
            }
        )
    return out


def summarize_match(row, ids):
    labels = refnames(ids)
    p, q = row["source_id"], row["source_id_secondary"]
    require(
        type(p) is int and type(q) is int and p != q and (p in labels or q in labels),
        "unrelated pair",
    )
    row = {k: (str(v) if isinstance(v, Decimal) else v) for k, v in row.items()}
    found = {
        "primary": labels.get(p, "additional"),
        "secondary": labels.get(q, "additional"),
        "both_candidates": {p, q} == set(ids),
        "has_separation": row["separation"] is not None,
        "digest": cat.digest(cat.encode(row)),
    }
    if row["separation"] is not None:
        r = float(row["separation"])
        require(isfinite(r) and r > 0, "invalid separation")
        found["separation_mas_nearest_integer"] = round(r)
        if row.get("position_angle") is not None:
            angle = radians(float(row["position_angle"]))
            found["catalog_epoch"] = scales(r * sin(angle), r * cos(angle))
    if "solution_type" in row:
        found.update(
            model=row["solution_type"],
            quality_bits=row.get("flags"),
            active_physical_flags=None
            if row.get("physical_flags") is None
            else sum(bool(v) for v in row["physical_flags"] if v is not None),
        )
    if "acceleration_flag" in row:
        found["acceleration_flag"] = row["acceleration_flag"]
    return found


def matches(db, file, key, ids):
    view = db.read_parquet(str(file), hive_partitioning=False)
    view.create_view("pairs", replace=True)
    fields = ["source_id", "source_id_secondary", "separation"]
    if key == "OpticalPair":
        fields.append("acceleration_flag")
    else:
        fields.extend(["position_angle", "solution_type", "flags", "physical_flags"])
    absent = sorted(set(fields) - set(view.columns))
    if absent:
        print("Absent", key, absent, flush=True)
    require(not absent, "schema changed")
    query = (
        "SELECT "
        + ",".join('"' + k + '"' for k in fields)
        + " FROM pairs WHERE source_id IN (?,?) OR source_id_secondary IN (?,?) ORDER BY source_id,source_id_secondary"
    )
    rows = db.execute(query, ids + ids).fetchall()
    # Finish the scalar query before the next relation replaces this view.
    ((total,),) = db.execute("SELECT COUNT(*) FROM pairs").fetchall()
    require(total > 0 and len(rows) < 128, "unexpected coverage")
    print(key, "total", total, "candidate matches", len(rows), flush=True)
    items = [summarize_match(dict(zip(fields, r, strict=True)), ids) for r in rows]
    return {"total": total, "records": items}


def study(online=False):
    import duckdb

    paths, files = regional.acquire(online)
    pair_paths, products = acquire(online)
    table, stats = regional.read(paths)
    ids = candidates(table)
    reference = calc.load()
    require(files == reference["files"], "first products changed")
    with duckdb.connect(":memory:", config={"threads": "2"}) as db:
        calc.verify(paths, table, stats, db)
        rel = related(db, paths["nss"][0], ids)
        require(len(rel) == reference["multiplicity_records"], "membership changed")
        extra = {k: matches(db, file, k, ids) for k, file in pair_paths.items()}
    return {
        "action": "ABSTAIN",
        "path_update": False,
        "blend_cleared": False,
        "complete_cone": False,
        "plan": PLAN,
        "regional": ix.BASE,
        "pair_index": PINS,
        "files": products,
        "relations": rel,
        "stellar": stellar(table["dr4"], ids),
        "pair_tables": extra,
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--fetch", action="store_true")
    args = cli.parse_args()
    result = study(args.fetch)
    encoded = cat.encode(result)
    print(
        "PAIR_SUMMARY",
        json.dumps(result, sort_keys=True, allow_nan=False, separators=(",", ":")),
    )
    print("PAIR_SHA256", cat.digest(encoded))
    dest = regional.FILES / "associations.json"
    if dest.exists():
        require(dest.read_bytes() == encoded, "association result changed")
    else:
        dest.write_bytes(encoded)
    old = cat.HERE / "associations.json"
    if old.exists():
        require(old.read_bytes() == encoded, "different public result")
