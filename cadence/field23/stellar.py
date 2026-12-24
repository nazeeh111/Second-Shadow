"""Check the separate 23 December star using eight pinned regional Gaia products.

Only digests and aggregate quantities leave the working directory. The field
may cross a partition boundary. No inference of absence or source identity.
"""

import argparse
import csv
import gzip
import hashlib
import json
import math
from dataclasses import dataclass
from pathlib import Path

from field import catalog as cat
from field import diagnostic as diag
from field import manifest, pairs, recheck, regional
from field.catalog import require

from .. import followup

HERE = Path(__file__).resolve().parent
PLAN = "3bee68cf04e76f439a7351041043c54f114ced06aabc556c3d0ca6dfe66ca85f"
REVISION = "fcfce6b4f6e7e0aad6467f7796be268668467667"
STAR = "3379109745411574528"
ORIGIN = (15 * (6 + 36 / 60 + 57.4055 / 3600), 21 + 31 / 60 + 33.491 / 3600)
SCALE = 2.1970 * 149597870.7 * diag.MAS
PA = 1.10
EPOCH = "2026-12-23T07:15:29.8Z"
REPORT = HERE / "stellar.json"
REGION = "5313"
MAX_ROWS = 4096


def fixed():
    ref, _ = followup.references()
    require(
        cat.digest((HERE / "plan.md").read_bytes()) == PLAN
        and ref["star"] == STAR
        and ref["astrometric"] == "06 36 57.4055 +21 31 33.491"
        and ref["printed"] == EPOCH
        and float(ref["pa_deg"]) == PA
        and float(ref["distance_au"]) == 2.1970,
        "different sources",
    )
    require(
        manifest.region(STAR).startswith(REGION) and int(STAR) >> 43 == 384160,
        "partition",
    )
    for name, expected in [
        (
            "files.json",
            "51627da69943964904ec6f3b3e485c4087d2766cb0ca14884f8493620548d4bb",
        ),
        (
            "associations.json",
            "32321e131e74f8041bea04cbe818c87bf803fc2393e6f028cc436e0abddd9fa0",
        ),
    ]:
        require(
            cat.digest((cat.HERE / name).read_bytes()) == expected, "object inventory"
        )
    pins = json.loads((cat.HERE / "files.json").read_bytes())
    pins.update(json.loads((cat.HERE / "associations.json").read_bytes())["files"])
    require(len(pins) == 8, "incomplete inventory")
    return pins


@dataclass(frozen=True)
class Target:
    event: int
    identifier: str
    origin: tuple[float, float]
    epoch: str
    scale: float
    angle: float
    region: str
    contract: str
    revision: str


DEFAULT = Target(111927, STAR, ORIGIN, EPOCH, SCALE, PA, REGION, PLAN, REVISION)


def distance(one, two):
    a = diag.separation(one, two)
    b = recheck.angle(one, two)
    require(
        abs(a - b) < 2e-8 and all((a <= r) == (b <= r) for r in (*diag.RINGS, 180)),
        "disagreement at an aperture boundary",
    )
    return a


def nearby(row, target=DEFAULT):
    return distance(diag.position(row), target.origin) <= 180


def read_first(path, target=DEFAULT):
    columns = cat.COMMON + cat.EXTRA["dr3"]
    hits = []
    n = 0
    with gzip.open(path, "rt", encoding="utf-8-sig", newline="") as stream:
        table = csv.reader((s for s in stream if not s.startswith("#")), strict=True)
        names = next(table)
        require(
            len(names) == len(set(names)) and set(columns) <= set(names), "DR3 schema"
        )
        keys = {k: names.index(k) for k in columns}
        for row in table:
            if not row:
                continue
            n += 1
            require(len(row) == len(names), "DR3 record")
            if abs(float(row[keys["dec"]]) - target.origin[1]) > 0.051:
                continue
            obj = {k: row[i] for k, i in keys.items()}
            if nearby(obj, target):
                hits.append(obj)
    require(0 < len(hits) <= MAX_ROWS < n, "incorrect DR3 cut")
    return n, hits


def select(db, paths, fields, condition, params):
    need = set(fields)
    total = 0
    outputs = []
    for path in paths:
        frame = db.read_parquet(str(path), hive_partitioning=False)
        require(need <= set(frame.columns), "missing data columns")
        frame.create_view("objects", replace=True)
        total += db.execute("SELECT COUNT(*) FROM objects").fetchone()[0]
        projection = ",".join('"' + k + '"' for k in fields)
        rows = db.execute(
            f"SELECT {projection} FROM objects WHERE " + condition + " LIMIT 4097",
            params,
        ).fetchall()
        require(len(rows) + len(outputs) <= MAX_ROWS, "selection overflow")
        for row in rows:
            require(type(row[0]) is int, "identifier precision")
            outputs.append(
                {
                    k: "" if v is None else str(v)
                    for k, v in zip(fields, row, strict=True)
                }
            )
    require(total > 0, "empty partition")
    return total, outputs


def index(rows):
    by = {cat.identifier(r["source_id"]): r for r in rows}
    require(len(rows) == len(by), "duplicate identifier")
    return by


def selected(n, items):
    rows = sorted(items, key=lambda r: tuple(sorted(r.items())))
    return {
        "regional_rows": n,
        "selected": len(rows),
        "sha256": cat.digest(cat.encode(rows)),
    }


def objects(paths, pair_paths, db, target=DEFAULT):
    n, rows = read_first(paths["dr3"][0], target)
    first = index(rows)
    require(target.identifier in first, "target absent")
    census = {"dr3": selected(n, rows)}
    n, assoc = select(
        db,
        paths["dr3_neighbourhood"],
        cat.NEIGHBORS,
        "dr3_source_id=?",
        [int(target.identifier)],
    )
    links = index(assoc)
    require(
        all(r["dr3_source_id"] == target.identifier for r in assoc)
        and len(links) < 128,
        "unexpected relation",
    )
    census["dr3_neighbourhood"] = selected(n, assoc)
    # Keep every declination within the conservative preliminary cut.
    # The final distance is spherical and agrees by two independent methods.
    n, stars = select(
        db,
        paths["dr4"],
        cat.COMMON + cat.EXTRA["dr4"],
        'abs("dec"-?)<=0.051 AND abs(ra-?)<=0.055',
        [target.origin[1], target.origin[0]],
    )
    second = index([r for r in stars if nearby(r, target)])
    require(
        second and all(manifest.region(k).startswith(target.region) for k in second),
        "DR4 region",
    )
    census["dr4"] = selected(n, list(second.values()))
    ids = sorted(map(int, links))
    holes = ",".join("?" for _ in ids)
    where = f"source_id IN ({holes})" if ids else "FALSE"
    n, multi = select(db, paths["nss"], ["source_id", "number_of_pairs"], where, ids)
    relations = index(multi)
    require(
        relations.keys() <= links.keys()
        and all(int(r["number_of_pairs"]) >= 0 for r in multi),
        "multiplicity",
    )
    census["nss"] = selected(n, multi)
    for key, path in sorted(pair_paths.items()):
        condition = (
            where + " OR source_id_secondary IN (" + holes + ")" if ids else "FALSE"
        )
        n, rr = select(
            db,
            [path],
            ["source_id", "source_id_secondary", "separation"],
            condition,
            ids * 2,
        )
        ids1 = {cat.identifier(r["source_id"]) for r in rr}
        ids2 = {cat.identifier(r["source_id_secondary"]) for r in rr}
        require(
            all(
                r["source_id"] != r["source_id_secondary"]
                and (r["source_id"] in links or r["source_id_secondary"] in links)
                for r in rr
            ),
            "unexpected pair",
        )
        census[key] = {
            **selected(n, rr),
            "links_as_first": len(links.keys() & ids1),
            "links_as_second": len(links.keys() & ids2),
        }
    return summarize(first, second, links, relations, census, target)


def motion(row, target=DEFAULT):
    epoch, mu, nu = [cat.number(row[x]) for x in ("ref_epoch", "pmra", "pmdec")]
    if None in (mu, nu, epoch):
        return None
    require(1990 < epoch < 2040, "catalog epoch")
    xy = diag.position(row)
    dt = diag.julian_year(target.epoch) - epoch
    x, y = diag.plane(*xy, *target.origin)
    u, v = recheck.tangent(xy, target.origin)
    require(math.hypot(x - u, y - v) < 1e-6, "projection disagreement")
    a, b = math.sin(math.radians(target.angle)), math.cos(math.radians(target.angle))
    offset = ((x + mu * dt) * a + (y + nu * dt) * b) * target.scale
    covariance = diag.covariance(row)
    variance = None
    if covariance is not None:
        w = [a, b, dt * a, dt * b]
        variance = math.fsum(
            w[i] * w[j] * t for i, r in enumerate(covariance) for j, t in enumerate(r)
        )
        require(variance > 0, "formal error")
    return {
        "cross_relative_to_chart_km": round(offset, 5),
        "formal_sigma_km": None
        if variance is None
        else round(target.scale * math.sqrt(variance), 5),
    }


def source(star, field, target=DEFAULT):
    require(
        index(list(field.values())) == field and star["source_id"] in field,
        "source index",
    )
    origin = diag.position(star)

    def other():
        for k, r in field.items():
            if k != star["source_id"]:
                yield (
                    distance(origin, diag.position(r)),
                    cat.number(r["phot_g_mean_mag"]),
                )

    neighbours = sorted(other(), key=lambda row: row[0])
    items = diag.aperture(list(field.values()), star)
    mag = cat.number(star["phot_g_mean_mag"])
    for row in items:
        picked = [v for d, v in neighbours if d <= row["arcsec"]]
        require(
            len(picked) == row["count"] and picked.count(None) == row["missing_g"],
            "count",
        )
        check = (
            None
            if None in (mag, *picked)
            else round(
                math.fsum(math.exp((mag - m) * math.log(10) / 2.5) for m in picked), 6
            )
        )
        require(row["other_over_target"] == check, "light ratio")
    return {
        "motion": motion(star, target),
        "nearest_arcsec": round(neighbours[0][0], 5) if neighbours else None,
        "aperture": items,
        "ruwe": cat.number(star["ruwe"]),
        "multiple_peak_fraction_percent": cat.number(star["ipd_frac_multi_peak"]),
    }


def summarize(first, second, links, relations, census, target=DEFAULT):
    original = first[target.identifier]
    dr3_target = {
        **source(original, first, target),
        "duplicated": cat.bit(original["duplicated_source"]),
        "listed_nss": cat.number(original["non_single_star"]),
    }
    candidates = []
    for k, r in sorted(links.items()):
        entry = {
            "probable": cat.bit(r["probable_match"]),
            "in_regional_field": k in second,
            "multiplicity_pairs": int(relations[k]["number_of_pairs"])
            if k in relations
            else None,
        }
        if k in second:
            star = second[k]
            entry.update(source(star, second, target))
            entry.update(
                {
                    name: cat.bit(star[name])
                    for name in ("unreliable_astrometry", "unreliable_g_photometry")
                }
            )
            entry["blend_indicator"] = cat.number(star["blended"])
        candidates.append(entry)
    return {
        "contract": target.contract,
        "revision": target.revision,
        "event": target.event,
        "dr3_id": target.identifier,
        "region": target.region,
        "region_inputs": census,
        "dr3": dr3_target,
        "dr4_associations": candidates,
        "unresolved_link_count": sum(
            not item["in_regional_field"] for item in candidates
        ),
        "complete_cone": False,
        "blend_cleared": False,
        "exclusion": False,
        "path_update": False,
        "field_validation": "PENDING",
        "action": "ABSTAIN",
    }


def run(fetch):
    import duckdb

    pins = fixed()
    paths, data = regional.acquire(fetch)
    other, extras = pairs.acquire(fetch)
    require({**data, **extras} == pins, "input recheck")
    with duckdb.connect(":memory:", config={"threads": "2"}) as db:
        obj = objects(paths, other, db)
    return cat.encode(obj)


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--fetch", action="store_true")
    value = run(args.parse_args().fetch)
    if REPORT.exists():
        require(REPORT.read_bytes() == value, "aggregate mismatch")
    print(
        "STELLAR23",
        json.dumps(
            json.loads(value), separators=(",", ":"), sort_keys=True, allow_nan=False
        ),
    )
    print("STELLAR23_DIGEST", hashlib.sha256(value).hexdigest())
