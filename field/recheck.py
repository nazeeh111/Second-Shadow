"""Independent angular selection, photometric ratios and covariance projection."""

import csv
import gzip
import json
from datetime import datetime
from itertools import combinations
from math import atan2, cos, degrees, dist, radians, sin, sqrt

from . import catalog as cat
from .catalog import require
from .pair_index import BASE

AXES = ("ra", "dec", "pmra", "pmdec")
ORIGIN = (cat.RA, cat.DEC)
RINGS = (1, 2, 3, 5, 10)


def xyz(pair):
    r, d = map(radians, pair)
    return (cos(r) * cos(d), sin(r) * cos(d), sin(d))


def dot(u, v):
    return sum(a * b for a, b in zip(u, v, strict=True))


def angle(a, b):
    """Angular distance in arcsec from the lengths of the sum and difference."""
    x, y = xyz(a), xyz(b)
    return 7200 * degrees(atan2(dist(x, y), dist(x, (-v for v in y))))


def point(r):
    return float(r["ra"]), float(r["dec"])


def tangent(q, base=ORIGIN):
    """Project onto a Cartesian east/north basis in mas."""
    a, d = map(radians, base)
    u = xyz(q)
    center = dot(u, xyz(base))
    require(center > 0.999, "not a local direction")
    east = (-sin(a), cos(a), 0)
    north = (-cos(a) * sin(d), -sin(a) * sin(d), cos(d))
    return tuple(degrees(dot(u, v) / center) * 3_600_000 for v in (east, north))


def year():
    t = datetime.fromisoformat(cat.event()["ca_utc"])
    return 2000 + (t.timestamp() - 946728000) / 31557600


def projection(row):
    t = year() - float(row["ref_epoch"])
    x, y = tangent(point(row))
    return x + t * float(row["pmra"]), y + t * float(row["pmdec"])


def axes():
    event = cat.event()
    a = radians(event["pa_deg"])
    return (sin(a), cos(a)), (cos(a), -sin(a))


def linear_result(row, scale):
    x, y = projection(row)
    t = year() - float(row["ref_epoch"])
    cross, _ = axes()
    u, v = cross
    terms = [
        float(row[k + "_error"]) * w
        for k, w in zip(AXES, (u, v, t * u, t * v), strict=True)
    ]
    variance = sum(xi**2 for xi in terms)
    for i, j in combinations(range(4), 2):
        variance += (
            2 * terms[i] * terms[j] * float(row[AXES[i] + "_" + AXES[j] + "_corr"])
        )
    s = sqrt(variance)
    return {
        "delta_east_mas": round(x, 4),
        "delta_north_mas": round(y, 4),
        "cross_scale_km": round(dot(cross, (x, y)) * scale, 4),
        "formal_cross_sigma_mas": round(s, 5),
        "formal_cross_sigma_km": round(s * scale, 5),
    }


def counts(paths, db):
    out = {}
    with gzip.open(paths["dr3"][0], "rt", encoding="utf-8-sig", newline="") as f:
        rows = csv.DictReader(v for v in f if v.strip() and not v.startswith("#"))
        ids = []
        n = 0
        for row in rows:
            n += 1
            if abs(float(row["dec"]) - cat.DEC) > 0.05:
                continue
            if angle(point(row), ORIGIN) <= 180:
                ids.append(row["source_id"])
        out["dr3"] = (n, sorted(ids))
    # An all-row haversine query, with no RA box and a different angular metric.
    ra, de = ORIGIN
    where = f"""sin(radians(("dec"-{de})/2))^2+
      cos(radians("dec")) * cos(radians({de})) * sin(radians((ra-{ra})/2))^2
      <= sin(radians(0.025))^2"""
    ids = []
    n = 0
    for file in paths["dr4"]:
        view = db.read_parquet(str(file), hive_partitioning=False)
        ((count,),) = view.count("*").fetchall()
        n += count
        ids.extend(
            str(r[0]) for r in view.filter(where).project("source_id").fetchall()
        )
    out["dr4"] = (n, sorted(ids))
    return out


def load():
    data = (cat.HERE / "regional.json").read_bytes()
    require(cat.digest(data) == BASE, "first regional study changed")
    result = json.loads(data)
    require(
        result["action"] == "ABSTAIN"
        and not any(
            result[f]
            for f in (
                "blend_cleared",
                "path_update",
                "catalog_coverage_verified",
                "complete_cone",
            )
        )
        and result["method"] == "regional_source_id_only"
        and result["event"] == cat.EVENT
        and result["plan"] == cat.SEAL
        and result["files"] == json.loads((cat.HERE / "files.json").read_bytes()),
        "unexpected claim",
    )
    return result


def verify(paths, records, index, db):
    result = load()
    require(index == result["inputs"], "first selection changed")
    second = counts(paths, db)
    scale = degrees(1) ** -1 * cat.event()["distance_au"] * 149597870.7 / 3_600_000
    require(round(scale, 7) == result["km_per_mas"], "distance scale")
    links = {r["source_id"] for r in records["dr3_neighbourhood"]}
    for k in ("dr3", "dr4"):
        n, ids = second[k]
        require(
            n == index[k]["total"]
            and ids == sorted(r["source_id"] for r in records[k]),
            "spherical selection disagreement",
        )
        byid = {r["source_id"]: r for r in records[k]}
        targets = sorted(links) if k == "dr4" else [cat.DR3]
        for key, ref in zip(targets, result["catalog_layers"][k], strict=True):
            star = byid[key]
            require(
                cat.digest(key.encode()) == ref["source_digest"]
                and linear_result(star, scale) == ref["linear_projection"],
                "motion or error disagreement",
            )
            for r, item in zip(RINGS, ref["aperture"], strict=True):
                stars = [
                    v
                    for i, v in byid.items()
                    if i != key and angle(point(v), point(star)) <= r
                ]
                light = [cat.number(v["phot_g_mean_mag"]) for v in stars]
                target = float(star["phot_g_mean_mag"])
                ratio = (
                    None
                    if None in light
                    else round(
                        sum(10 ** (-m / 2.5) for m in light) / 10 ** (-target / 2.5), 6
                    )
                )
                require(
                    item
                    == {
                        "arcsec": r,
                        "count": len(light),
                        "missing_g": light.count(None),
                        "other_over_target": ratio,
                    },
                    "aperture disagreement",
                )
        print(
            "Reconstructed",
            k,
            n,
            len(ids),
            "selected and",
            len(targets),
            "projections",
            flush=True,
        )


if __name__ == "__main__":
    d = load()
    print("First regional digest and limitations verified", d["action"])
