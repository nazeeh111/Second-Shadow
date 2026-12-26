"""Acquire the two predeclared bearing controls. Persist no Gaia catalogue rows."""

import argparse
import csv
import gzip
import hashlib
import json
import math
import re
from collections import Counter
from decimal import Decimal as D
from pathlib import Path
from urllib.parse import urlencode

from field.catalog import digest, encode, require
from track import source

from . import bearing as b
from . import sources, stellar, verify

PLAN = "de26885e80c930f6fed3e27159412e1e9c4f5bbcb9651f18277cfede49c07986"
REV = "8f3e6d3f213ac6f2db7cf09cd19750b785cff76a"
INPUTS = "d0858c0dd2511b1cdd56cfeb7a164a7f8178f24b2777b5ff33a038198de207e7"
TIMES = [f"2026-Dec-30 15:57:{s}" for s in (12, 13, 14)]
ARGS = {
    **source.ARGS,
    "START_TIME": "2026-12-30 15:57:12",
    "STOP_TIME": "2026-12-30 15:57:14",
    "STEP_SIZE": "2",
    "QUANTITIES": "1,2,20",
    "APPARENT": "AIRLESS",
}
URL = (
    source.API
    + "?"
    + urlencode({"format": "json", **{k: "'" + v + "'" for k, v in ARGS.items()}})
)
LABELS = [
    "utc",
    "icrf_ra_deg",
    "icrf_dec_deg",
    "apparent_ra_deg",
    "apparent_dec_deg",
    "range_au",
    "rate_kms",
]


def prior():
    require(
        digest((b.HOME / "direct-plan.md").read_bytes()) == PLAN
        and digest(b.RESULT.read_bytes()) == INPUTS
        and encode(b.analyze()) == b.RESULT.read_bytes(),
        "changed task",
    )


def parse_reply(raw):
    reply = json.loads(raw)
    require(
        not reply.get("error"),
        "Horizons query rejected " + str(reply.get("error", ""))[:120],
    )
    signature = reply["signature"]
    require(
        signature
        in [{"source": "NASA/JPL Horizons API", "version": x} for x in ("1.2", "1.3")],
        "unrecognized response",
    )
    text = reply["result"]
    require(text.count("$$SOE") == text.count("$$EOE") == 1, "one ephemeris")
    intro, rest = text.split("$$SOE")
    lines = rest.split("$$EOE")[0].strip().splitlines()
    targets = re.findall(
        r"^Target body name:\s+396 Aeolia\b[^\n]*?\{source: JPL#([0-9]+)\}", intro, re.MULTILINE
    )
    centers = re.findall(
        r"^Center body name:\s+Earth \(399\)\s+\{source: (DE[0-9]+)\}", intro, re.MULTILINE
    )
    require(
        targets == ["79"]
        and centers == ["DE441"]
        and re.findall(r"^Center-site name:\s*(\S+)\s*$", intro, re.MULTILINE)
        == ["GEOCENTRIC"],
        "check orbit and reference center",
    )
    (line,) = [s for s in intro.splitlines() if "Date__" in s and "delta" in s]
    header = source.fields(line)
    key = [re.sub("[^a-z0-9]", "", label.lower()) for label in header]
    require(
        len(key) == 9
        and header[0] in ("Date__(UT)__HR:MN:SC", "Date__(UT)__HR:MN:SC.fff")
        and key[1:5] == ["", "", "raicrf", "decicrf"]
        and key[5:7] in (["raaapp", "decaapp"], ["raaappar", "decaappar"])
        and key[7:] == ["delta", "deldot"],
        "unexpected angle headings " + str(header)[:240],
    )
    positions = []
    for epoch, row in zip(TIMES, lines, strict=True):
        fields = source.fields(row)
        stamp = epoch + (".000" if key[0].endswith("fff") else "")
        require(
            len(fields) == 9 and fields[:3] == [stamp, "", ""],
            "epochs or flags " + str(fields[:3])[:100],
        )
        positions.append([epoch, *fields[3:]])
    result = {
        "url": URL,
        "signature": signature,
        "response_sha256": digest(raw),
        "orbit": "JPL79",
        "earth": "DE441",
        "frame": "geocentric",
        "plan_sha256": PLAN,
        "columns": LABELS,
        "samples": positions,
    }
    valid_rays(result)
    return result


def valid_rays(doc):
    require(
        doc["url"] == URL
        and doc["orbit"] == "JPL79"
        and doc["earth"] == "DE441"
        and doc["frame"] == "geocentric"
        and doc["plan_sha256"] == PLAN
        and doc["columns"] == LABELS
        and re.fullmatch("[0-9a-f]{64}", doc["response_sha256"])
        and doc["signature"]
        in [{"source": "NASA/JPL Horizons API", "version": x} for x in ("1.2", "1.3")],
        "wrong ephemeris identity",
    )
    for row, t in zip(doc["samples"], TIMES, strict=True):
        require(
            len(row) == 7
            and row[0] == t
            and all(
                isinstance(q, str) and re.fullmatch(r"[-+]?[0-9]+\.[0-9]{7,}", q)
                for q in row[1:5]
            )
            and all(
                isinstance(q, str) and re.fullmatch(r"[-+]?[0-9]+\.[0-9]+", q)
                for q in row[5:]
            ),
            "format or lost precision",
        )
        a, d, c, e, r, v = map(D, row[1:])
        require(
            97 < a < 98
            and 21 < d < 22
            and 97 < c < 98
            and 21 < e < 22
            and a < c
            and 2 < r < 3
            and abs(v) < 100,
            "plausibility or reversed frames",
        )


def propagate(row, reference):
    # Use the same Julian-year model and tangent point as the earlier regional check.
    ra, dec = b.parse(b.ICRF)
    star = (D(str(row["ra"])), D(str(row["dec"])))
    east, north = b.point((ra, dec), star)
    norm = math.sqrt(1 - east * east - north * north)
    dt = (
        2000
        + (verify.WHEN.timestamp() - 946728000) / (365.25 * 86400)
        - float(row["ref_epoch"])
    )
    u = east / (norm * b.MAS) + dt * float(row["pmra"])
    v = north / (norm * b.MAS) + dt * float(row["pmdec"])
    angle = math.radians(1.08)
    cross = (u * math.sin(angle) + v * math.cos(angle)) * verify.KM
    expected = reference["motion"]["cross_relative_to_chart_km"]
    other, sigma = verify.tilt(row)
    require(
        math.isfinite(u)
        and math.isfinite(v)
        and max(abs(u), abs(v)) < 1000
        and abs(cross - other) < 0.000001
        and round(other, 5) == expected
        and round(sigma, 5) == reference["motion"]["formal_sigma_km"],
        "independent catalogue projection",
    )
    # Direct propagation in local RA and declination is a separate check on
    # sign, cos(dec), epoch and units. The tangent point differs very slightly.
    x = float(star[0] - ra) * 3600000 * math.cos(float(star[1]) * b.RAD) + dt * float(
        row["pmra"]
    )
    y = float(star[1] - dec) * 3600000 + dt * float(row["pmdec"])
    require(math.hypot(x - u, y - v) < 5e-5, "tangent propagation")
    return {
        "east_mas": round(u, 7),
        "north_mas": round(v, 7),
        "reference_epoch": float(row["ref_epoch"]),
        "cross_km": expected,
        "formal_cross_sigma_km": reference["motion"]["formal_sigma_km"],
    }


def catalogue(root):
    import duckdb

    report = verify.summary((b.HOME / "stellar.json").read_bytes())
    products = stellar.prior()["products"]
    for name, spec in products.items():
        obj = root / name
        require(
            obj.is_file()
            and not obj.is_symlink()
            and obj.stat().st_size == spec["bytes"],
            "missing or changed input",
        )
        with obj.open("rb") as fp:
            require(
                hashlib.file_digest(fp, "sha256").hexdigest() == spec["sha256"],
                "manifest mismatch",
            )

    def paths(prefix):
        return sorted(str(root / k) for k in products if k.startswith(prefix))

    (path,) = paths("GaiaSource_38")
    with gzip.open(path, "rt", encoding="utf-8-sig", newline="") as raw:
        data = csv.DictReader((s for s in raw if not s.startswith("#")), strict=True)
        require(
            all(n == 1 for n in Counter(data.fieldnames).values()), "ambiguous names"
        )
        (old,) = [r for r in data if r["source_id"] == sources.STAR]

    with duckdb.connect(":memory:", config={"threads": "2"}) as db:
        db.read_parquet(
            paths("Dr3Neighbourhood_"), hive_partitioning=False
        ).create_view("ids")
        ((name, probable),) = db.execute(
            "SELECT source_id,probable_match FROM ids WHERE dr3_source_id=?",
            [verify.STAR],
        ).fetchall()
        require(type(name) is int and bool(probable), "catalogue association")
        db.read_parquet(paths("GaiaSource_5312_"), hive_partitioning=False).create_view(
            "targets"
        )
        result = db.execute(
            'SELECT ref_epoch,ra,"dec",pmra,pmdec,ra_error,dec_error,pmra_error,pmdec_error,'
            "ra_dec_corr,ra_pmra_corr,ra_pmdec_corr,dec_pmra_corr,dec_pmdec_corr,pmra_pmdec_corr "
            "FROM targets WHERE source_id=?",
            [name],
        )
        (match,) = result.fetchall()
        new = dict(zip((x[0] for x in result.description), match, strict=True))
    (link,) = report["dr4_associations"]
    return {
        "event": 111934,
        "plan_sha256": PLAN,
        "inventory_sha256": stellar.INVENTORY,
        "dr3": propagate(old, report["dr3"]),
        "dr4_association": propagate(new, link),
        "parallax": False,
        "radial_velocity": False,
        "action": "ABSTAIN",
    }


def acquire(label, folder):
    prior()
    b.check_live()
    if label == "rays":
        raw = sources.request(URL, 500000)
        # On a format change report only the public headings.
        try:
            data = parse_reply(raw)
        except (ValueError, KeyError):
            for line in (
                json.loads(raw).get("result", "").split("$$SOE")[0].splitlines()
            ):
                if line.startswith(
                    (
                        "Target body name:",
                        "Center body name:",
                        "Center-site name:",
                        " Date__",
                    )
                ):
                    print("Check header", ascii(line[:260]))
            raise
    else:
        data = catalogue(folder)
    print(
        "Bearing_" + label,
        json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False),
        flush=True,
    )
    dest = b.HOME / ("direct-" + label + ".json")
    if dest.exists():
        known = json.loads(dest.read_bytes())
        if label == "rays":
            # Response bytes can change when the generation timestamp changes.
            known["response_sha256"] = data["response_sha256"]
        require(
            known == data, "new numerical input or source metadata, review required"
        )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("source", choices=("rays", "catalogue"))
    cli.add_argument("--folder", type=Path, default=sources.CACHE)
    args = cli.parse_args()
    acquire(args.source, args.folder)
