"""Independently test the 30 December aggregate, optionally from local Gaia objects.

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
STAR = 3376075917951396096
PIN = "ad4e9369b608140c93bd756c7d7413d599871722ee1ce800b66568971a26b786"
FILES = "1cb37c415d9c6bd23798fb925fd5d6be407af101888ad1beec011e6e8086e170"
CENTER = (15 * (6 + 29 / 60 + 50.6175 / 3600), 21 + 33 / 60 + 0.019 / 3600)
ARC_MAS = math.radians(1 / 3600000)
KM = 149597870.7 * 2.1905 * ARC_MAS
WHEN = datetime.fromisoformat("2026-12-30T15:57:13+00:00")


def check(flag, name):
    if not flag:
        raise ValueError("withhold interpretation: " + name)


def summary(data):
    check(hashlib.sha256(data).hexdigest() == PIN, "source digest")
    report = json.loads(data)
    check(
        report["event"] == 111934
        and report["dr3_id"] == str(STAR)
        and report["region"] == "5312"
        and report["inventory_sha256"] == FILES
        and report["action"] == "ABSTAIN"
        and report["field_validation"] == "PENDING"
        and not any(
            report[k]
            for k in ("complete_cone", "path_update", "blend_cleared", "exclusion")
        ),
        "scope",
    )
    first = report["dr3"]
    (second,) = report["dr4_associations"]
    check(
        second["in_regional_field"]
        and second["probable"]
        and not report["unresolved_link_count"],
        "match",
    )
    for body in first, second:
        items = body["aperture"]
        check(
            [r["arcsec"] for r in items] == [1, 2, 3, 5, 10]
            and [r["count"] for r in items] == [0, 0, 0, 0, 1]
            and not any(r["missing_g"] for r in items)
            and 0.009 < items[-1]["other_over_target"] < 0.010
            and 7.98 < body["nearest_arcsec"] < 8,
            "nearby source",
        )
    return report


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
    u, v = math.sin(math.radians(1.08)), math.cos(math.radians(1.08))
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
    members = [r for r in rows if gap(r, center) <= 180]
    check(
        len(members) == count == len({int(r["source_id"]) for r in members}),
        "regional membership",
    )
    (star,) = [r for r in members if int(r["source_id"]) == identity]
    rest = [(gap(r, star), r) for r in members if int(r["source_id"]) != identity]
    nearest, other = min(rest, key=lambda v: v[0])
    check(round(nearest, 5) == comparison["nearest_arcsec"], "nearest separation")
    check(
        abs(float(star["ruwe"]) - comparison["ruwe"]) < 1e-6
        and float(star["ipd_frac_multi_peak"])
        == comparison["multiple_peak_fraction_percent"],
        "stellar quality",
    )
    for row in comparison["aperture"]:
        interior = [r for distance, r in rest if distance <= row["arcsec"]]
        val = math.fsum(
            10 ** (0.4 * (float(star["phot_g_mean_mag"]) - float(r["phot_g_mean_mag"])))
            for r in interior
        )
        check(
            len(interior) == row["count"] and round(val, 6) == row["other_over_target"],
            "photometric contamination",
        )
    shift, sigma = tilt(star)
    check(
        round(shift, 5) == comparison["motion"]["cross_relative_to_chart_km"]
        and round(sigma, 5) == comparison["motion"]["formal_sigma_km"],
        "projected fit",
    )
    # Use a position angle and a separation to draw a relative finder.
    # Retain no absolute coordinates, source ID or catalogue photometry here.
    a, b = map(math.radians, (float(star["dec"]), float(other["dec"])))
    t = math.radians(float(other["ra"]) - float(star["ra"]))
    pa = math.atan2(
        math.cos(b) * math.sin(t),
        math.sin(b) * math.cos(a) - math.cos(b) * math.sin(a) * math.cos(t),
    )
    east, north = nearest * math.sin(pa), nearest * math.cos(pa)
    return shift, {
        "catalogue_epoch": float(star["ref_epoch"]),
        "delta_g": round(
            float(other["phot_g_mean_mag"]) - float(star["phot_g_mean_mag"]), 4
        ),
        "east_arcsec": round(east, 4),
        "north_arcsec": round(north, 4),
        "separation_arcsec": round(nearest, 5),
        "position_angle_deg": round(math.degrees(pa) % 360, 4),
    }


def verify(data, root):
    import duckdb

    manifest = (BASE / "files.json").read_bytes()
    check(hashlib.sha256(manifest).hexdigest() == FILES, "source manifest")
    pins = json.loads(manifest)["products"]
    check(len(pins) == 9, "product count")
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
    first_value, original = locate(screened, STAR, data["dr3"], meta["dr3"]["selected"])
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
        cols = 'source_id,ref_epoch,ra,"dec",pmra,pmdec,phot_g_mean_mag,ruwe,ipd_frac_multi_peak,ra_error,dec_error,pmra_error,pmdec_error,ra_dec_corr,ra_pmra_corr,ra_pmdec_corr,dec_pmra_corr,dec_pmdec_corr,pmra_pmdec_corr'
        # Only the DR4 Parquet product has this prefix. No longitude cut.
        samples = names("GaiaSource_5312_")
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
        second, exchange = locate(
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
    info = {
        "dr3": original,
        "dr4": exchange,
        "delta_cross_km": round(first_value - second, 7),
        "event": 111934,
        "blend_cleared": False,
    }
    print(
        "Offset30",
        json.dumps(info, sort_keys=True, separators=(",", ":"), allow_nan=False),
    )
    known = BASE / "offsets.json"
    if known.exists():
        check(
            (json.dumps(info, sort_keys=True, indent=2) + "\n").encode("ascii")
            == known.read_bytes(),
            "changed offset",
        )
    return info


if __name__ == "__main__":
    arg = argparse.ArgumentParser(description=__doc__)
    arg.add_argument("--inputs", type=Path)
    args = arg.parse_args()
    record = summary((BASE / "stellar.json").read_bytes())
    if args.inputs:
        verify(record, args.inputs)
    print("Regional data only. Keep the two fits separate. ABSTAIN.")
