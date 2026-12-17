"""Reproduce Aeolia rows with DuckDB 1.4.3. Run with --check for byte comparison."""

import hashlib
import json
import math
import sys
from pathlib import Path
from xml.etree import ElementTree as ET

import duckdb

here = Path(__file__).resolve().parent
base = "https://cdn.gea.esac.esa.int/Gaia/gdr4/Performance_verification/"
tables = {}
for kind, count, columns, digest in [
    ("PhysModel", 719, 22, "c62aa8b5fbebf63797152291c73ed5a7"),
    ("Detections", 1200, 16, "b76f820c0db43b2c682218130d7dceef"),
]:
    key = "AstrometricSatellite" + kind
    path = here / (key + ".parquet")
    data = path.read_bytes()
    if hashlib.md5(data).hexdigest() != digest:
        raise ValueError(path)
    source = duckdb.read_parquet(str(path))
    if source.shape != (count, columns):
        raise ValueError(source.shape)
    # Drain the metadata query before the subsequent relation scan and
    # require exactly one VOTable. A duplicate must never select a first row.
    ((xml,),) = duckdb.execute(
        "select value from parquet_kv_metadata(?) where key='IVOA.VOTable-Parquet.content'",
        [str(path)],
    ).fetchall()
    units = {
        field.attrib["name"]: field.get("unit")
        for field in ET.fromstring(xml).findall(".//{*}FIELD")
    }
    if list(units) != source.columns:
        raise ValueError("Schema changed")
    matches = []
    for row in source.filter("number_mp = 396").fetchall():
        matches.append(
            {k: str(v) if k.endswith("_id") else v for k, v in zip(source.columns, row)}
        )
    if not matches or {m["source_id"] for m in matches} != {"-4284963336"}:
        raise ValueError("Check target identity")
    tables[kind] = dict(
        url=base + key + "/data/" + path.name,
        checksum_url=base + key + "/_MD5SUM.txt",
        md5=digest,
        sha256=hashlib.sha256(data).hexdigest(),
        total_rows=count,
        units=units,
        rows=matches,
    )
radii = {m["radius"] for m in tables["Detections"]["rows"]}
if len(radii) != 1:
    raise ValueError("Different radius conventions")
r0 = radii.pop()
scales = []
for model in tables["PhysModel"]["rows"]:
    for branch in ["1", "2"]:
        k = model["k" + branch]
        s = model["rel_separation" + branch]
        for convention, r in [
            ("area_equivalent", r0 / math.hypot(1, k)),
            ("primary", r0),
        ]:
            scales.append(
                dict(
                    model_number=model["model_number"],
                    branch=branch,
                    radius_convention=convention,
                    primary_radius_km=round(r, 4),
                    satellite_diameter_km=round(2 * r * k, 4),
                    separation_km=round(r * s, 4),
                )
            )
out = here / "aeolia.json"
result = (
    json.dumps(
        dict(tables=tables, conditional_scales=scales), indent=2, allow_nan=False
    )
    + "\n"
)
if "--check" in sys.argv:
    public = json.loads((here / "scales.json").read_text())
    if (
        hashlib.sha256(result.encode()).hexdigest() != public["extract_sha256"]
        or public["conditional_scales"] != scales
        or any(
            tables[k][name] != v
            for k, source in public["sources"].items()
            for name, v in source.items()
        )
    ):
        raise ValueError("Extraction differs")
    print("Verified both ESA MD5s, schemas, raw matches and scales")
else:
    out.write_text(result)
