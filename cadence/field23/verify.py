"""Independently test the 23 December aggregate, optionally from local Gaia objects.

The cold reader below uses a declination-only preliminary cut. It reconstructs
the two matched positions from the individual rows without reading any target
position, association flag or nearest distance from the generating routine.
"""

import argparse
import csv
import gzip
import hashlib
import json
import math
from datetime import datetime
from pathlib import Path

BASE = Path(__file__).resolve().parent
DATA = BASE.parents[1] / "field"
STAR = 3379109745411574528
PIN = "a6fe130facd353bf4067f411c8730e4cffb1c6488ff05d23e30912373ad517c9"
CENTER = (99 + 15 * 57.4055 / 3600, 21 + 31 / 60 + 33.491 / 3600)
ARC_MAS = math.radians(1 / 3600000)
KM = 149597870.7 * 2.197 * ARC_MAS
WHEN = datetime.fromisoformat("2026-12-23T07:15:29.8+00:00")


def check(flag, name):
    if not flag:
        raise ValueError("withhold interpretation: " + name)


def summary(data):
    check(hashlib.sha256(data).hexdigest() == PIN, "source digest")
    doc = json.loads(data)
    check(
        int(doc["dr3_id"]) == STAR
        and doc["action"] == "ABSTAIN"
        and not any(
            doc[k]
            for k in ("complete_cone", "blend_cleared", "path_update", "exclusion")
        )
        and doc["field_validation"] == "PENDING",
        "review flags",
    )
    dr3 = doc["dr3"]
    (one,) = doc["dr4_associations"]
    check(
        one["probable"]
        and one["in_regional_field"]
        and doc["unresolved_link_count"] == 0,
        "association",
    )
    for row in (dr3, one):
        check(
            [r["arcsec"] for r in row["aperture"]] == [1, 2, 3, 5, 10]
            and all(
                r["missing_g"] == r["count"] == r["other_over_target"] == 0
                for r in row["aperture"]
            )
            and row["nearest_arcsec"] > 10,
            "photometric neighbourhood",
        )
    delta = (
        dr3["motion"]["cross_relative_to_chart_km"]
        - one["motion"]["cross_relative_to_chart_km"]
    )
    check(round(delta, 5) == 1.34355, "projected separation")
    return doc


def direction(row):
    r, d = map(math.radians, (float(row["ra"]), float(row["dec"])))
    return complex(math.cos(r), math.sin(r)) * math.cos(d), math.sin(d)


def gap(a, b):
    p, q = direction(a)
    u, v = direction(b)
    # A chord norm avoids the loss of precision of acos at small angles.
    return 7200 * math.degrees(math.asin(math.hypot(abs(p - u), q - v) / 2))


def tilt(r):
    p, z = direction(r)
    ra, dec = map(math.radians, CENTER)
    rotate = p * complex(math.cos(ra), -math.sin(ra))
    denominator = rotate.real * math.cos(dec) + z * math.sin(dec)
    x = rotate.imag / denominator / ARC_MAS
    y = (z * math.cos(dec) - rotate.real * math.sin(dec)) / denominator / ARC_MAS
    dt = (
        2000 + (WHEN.timestamp() - 946728000) / (365.25 * 86400) - float(r["ref_epoch"])
    )
    u, v = math.sin(math.radians(1.1)), math.cos(math.radians(1.1))
    value = KM * (u * x + v * y + dt * (u * float(r["pmra"]) + v * float(r["pmdec"])))
    out = []
    variance = 0.0
    for key, mag in zip(
        ("ra", "dec", "pmra", "pmdec"), (u, v, u * dt, v * dt), strict=True
    ):
        effect = KM * mag * float(r[key + "_error"])
        variance += effect**2
        for prev, other in out:
            variance += 2 * effect * other * float(r[prev + "_" + key + "_corr"])
        out.append((key, effect))
    return value, math.sqrt(variance)


def locate(rows, identity, comparison, count):
    center = dict(zip(("ra", "dec"), CENTER, strict=True))
    members = {int(t["source_id"]): t for t in rows if gap(t, center) <= 180}
    check(len(members) == count and identity in members, "180 arcsec set")
    target = members.pop(identity)
    angles = [gap(t, target) for t in members.values()]
    check(
        round(min(angles), 5) == comparison["nearest_arcsec"] > 10, "nearest neighbour"
    )
    check(
        abs(float(target["ruwe"]) - comparison["ruwe"]) < 1e-6
        and float(target["ipd_frac_multi_peak"])
        == comparison["multiple_peak_fraction_percent"]
        == 0,
        "stellar indicators",
    )
    shift, sigma = tilt(target)
    check(
        round(shift, 5) == comparison["motion"]["cross_relative_to_chart_km"]
        and round(sigma, 5) == comparison["motion"]["formal_sigma_km"],
        "position and uncertainty",
    )
    return shift


def verify(data, root):
    import duckdb

    check(
        hashlib.sha256((DATA / "files.json").read_bytes()).hexdigest()
        == "51627da69943964904ec6f3b3e485c4087d2766cb0ca14884f8493620548d4bb"
        and hashlib.sha256((DATA / "associations.json").read_bytes()).hexdigest()
        == "32321e131e74f8041bea04cbe818c87bf803fc2393e6f028cc436e0abddd9fa0",
        "file list",
    )
    pins = (
        json.loads((DATA / "files.json").read_bytes())
        | json.loads((DATA / "associations.json").read_bytes())["files"]
    )
    for name, expected in pins.items():
        f = root / name
        check(
            f.is_file()
            and not f.is_symlink()
            and f.stat().st_size == expected["bytes"],
            "file identity",
        )
        with f.open("rb") as stream:
            check(
                hashlib.file_digest(stream, "sha256").hexdigest() == expected["sha256"],
                "object identity",
            )
    meta = data["region_inputs"]

    def names(prefix):
        return sorted(str(root / k) for k in pins if k.startswith(prefix))

    (first,) = names("GaiaSource_38")
    with gzip.open(first, "rt", encoding="utf-8-sig", newline="") as source:
        items = csv.DictReader(
            (row for row in source if not row.startswith("#")), strict=True
        )
        screened = []
        total = 0
        for row in items:
            total += 1
            if abs(float(row["dec"]) - CENTER[1]) < 0.06:
                screened.append(row)
    check(total == meta["dr3"]["regional_rows"], "DR3 regional count")
    first_value = locate(screened, STAR, data["dr3"], meta["dr3"]["selected"])
    with duckdb.connect(":memory:", config={"threads": "2"}) as db:

        def query(group, key, fields, test, args):
            files = names(group + "_")
            check(files, "table missing")
            db.read_parquet(files, hive_partitioning=False).create_view(
                "sky", replace=True
            )
            check(
                db.execute("SELECT COUNT(*) FROM sky").fetchone()[0]
                == meta[key]["regional_rows"],
                "regional count",
            )
            payload = db.execute(f"SELECT {fields} FROM sky WHERE " + test, args)
            cols = [f[0] for f in payload.description]
            return [dict(zip(cols, row, strict=True)) for row in payload.fetchall()]

        (link,) = query(
            "Dr3Neighbourhood",
            "dr3_neighbourhood",
            "source_id,probable_match",
            "dr3_source_id=?",
            [STAR],
        )
        candidate = link["source_id"]
        check(
            type(candidate) is int
            and link["probable_match"]
            and meta["dr3_neighbourhood"]["selected"] == 1,
            "target match",
        )
        cols = 'source_id,ref_epoch,ra,"dec",pmra,pmdec,ruwe,ipd_frac_multi_peak,ra_error,dec_error,pmra_error,pmdec_error,ra_dec_corr,ra_pmra_corr,ra_pmdec_corr,dec_pmra_corr,dec_pmdec_corr,pmra_pmdec_corr'
        # Only the DR4 Parquet product has this prefix. No longitude cut.
        samples = names("GaiaSource_5313_")
        db.read_parquet(samples, hive_partitioning=False).create_view(
            "stars", replace=True
        )
        check(
            db.execute("select count(*) from stars").fetchone()[0]
            == meta["dr4"]["regional_rows"],
            "DR4 count",
        )
        payload = db.execute(
            "SELECT " + cols + ' FROM stars WHERE "dec" BETWEEN ? AND ?',
            [CENTER[1] - 0.06, CENTER[1] + 0.06],
        )
        fields = [d[0] for d in payload.description]
        rows = [dict(zip(fields, r, strict=True)) for r in payload.fetchall()]
        second = locate(
            rows, candidate, data["dr4_associations"][0], meta["dr4"]["selected"]
        )
        for key in ("NssResolvedPair", "NssResolvedPairSupp", "OpticalPair"):
            check(
                not query(
                    key,
                    key,
                    "source_id",
                    "? IN (source_id,source_id_secondary)",
                    [candidate],
                )
                and meta[key]["selected"] == 0,
                "pair membership",
            )
        check(
            not query("NssMultiplicity", "nss", "source_id", "source_id=?", [candidate])
            and meta["nss"]["selected"] == 0,
            "multiplicity",
        )
    print(
        "Eight inputs and two catalogue fits agree with the aggregate. Raw difference (km)",
        round(first_value - second, 7),
    )


if __name__ == "__main__":
    arg = argparse.ArgumentParser(description=__doc__)
    arg.add_argument("--inputs", type=Path)
    args = arg.parse_args()
    record = summary((BASE / "stellar.json").read_bytes())
    if args.inputs:
        verify(record, args.inputs)
    print("Regional data only. Keep the two fits separate. ABSTAIN.")
