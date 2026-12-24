"""Regenerate the 14 public geometric references, a KML overlay and a clock template."""

import argparse
import csv
import io
import json
import math
from datetime import timedelta
from hashlib import sha256
from xml.etree import ElementTree as et

from .. import visibility as sky
from . import check, land
from . import check_clock as independent
from . import clock as n

ROOT = n.sources.ROOT
WEB = ROOT / "docs"
START, END = -148, 182
REFS = (112, 112.25, 113, 114, 115, 116, 116.75, 117, 118, 119, 120, 120.25, 121, 122)
ALT = {112.25: 112, 116.75: 117, 120.25: 120}
TITLE = "(396) Aeolia | 30 December 2026 | simulated references"
NAMESPACE = "http://www.opengis.net/kml/2.2"
BANNER = (
    "ABSTAIN. Nominal system reference only. No confirmed site, access or observer."
)
NAMES = (
    "event",
    "crossing_utc",
    "east_deg",
    "north_deg",
    "kind",
    "mask",
    "nominal_utc",
    "target_floor_deg",
    "sun_ceiling_deg",
    "deployment",
    "decision",
)


def require(ok, why):
    if not ok:
        raise ValueError(why)


def grid():
    check.validate()
    rings = land.read()
    raw = n.OUT.read_bytes()
    require(n.encode(n.read()) == raw, "clock report")
    result = json.loads(raw)
    independent.verify(result)
    require(
        result["utc"] == ["15:54:45", "16:00:15"] and result["duration_s"] == 330,
        "clock interval",
    )
    data = sky.OUT.read_bytes()
    require(
        sha256(data).hexdigest()
        == "35fac3514fc0d35c8e8c1e823d7924b89f24cc09f63e902666d524151291f7a9",
        "map source",
    )
    known = {
        int(q["lon_E"]): q
        for q in csv.DictReader(io.StringIO(data.decode()))
        if q["kind"] == "reference"
        and q["event"] == "gm30"
        and 112 <= float(q["lon_E"]) <= 122
    }
    require(len(known) == 11, "integer grid")
    track = sky.elements()["gm30"]
    require(
        track.epoch == n.REF
        and track.when(START).strftime("%H:%M:%S") == result["utc"][0]
        and track.when(END).strftime("%H:%M:%S") == result["utc"][1],
        "epoch",
    )
    points = []
    for east in REFS:
        lon = east
        lat = sky.latitude(track, lon)
        t, v = sky.intercept(track, lat, lon)
        require(abs(v) < 0.001 and n.LAT[0] <= lat <= n.LAT[1], "wrong reference")
        if east in known:
            row = known[east]
            require(
                row["deployment"] == "NONE"
                and float(row["lat_N"]) == lat
                and track.when(t)
                .isoformat(timespec="milliseconds")
                .replace("+00:00", "Z")
                == row["geometric_utc"],
                "earlier time or position changed",
            )
        lo, hi = n.enclosure(
            (n.R(str(lat)),) * 2, (n.R(str(lon)),) * 2, (0, 0), (0, 0)
        )[-1]
        require(lo <= t * 1e6 <= hi, "projection disagreement")
        # Sample the actual common bracket including both endpoints, not a
        # shifted interval per meridian. Use the registered five-second pad.
        target, sun = zip(
            *(sky.elevations(track, lat, lon, START + j * 10) for j in range(34)),
            strict=True,
        )
        low = math.floor(100 * (min(target) - 5 * sky.RATE)) / 100
        high = math.ceil(100 * (max(sun) + 5 * sky.RATE)) / 100
        require(sky.outcome(low, high, sky.SKY[0]) == "pass", "outside altitude screen")
        stamp = (track.when(t) + timedelta(milliseconds=500)).strftime("%H:%M:%S")
        points.append(
            {
                "event": 111934,
                "crossing_utc": f"2026-12-30T{stamp}Z",
                "east_deg": east,
                "north_deg": lat,
                "mask": land.where(rings, lon, lat),
                "kind": "alternate" if east in ALT else "reference",
                "nominal_utc": stamp,
                "target_floor_deg": low,
                "sun_ceiling_deg": high,
                "deployment": "SIMULATED",
                "decision": "ABSTAIN",
            }
        )
    require(
        len(points) == 14 and all(r["mask"] in ("land", "water") for r in points),
        "coast classification",
    )
    return points


def overlay(points):
    root = et.Element("kml", xmlns=NAMESPACE)
    d = et.SubElement(root, "Document")
    et.SubElement(d, "name").text = TITLE
    et.SubElement(d, "description").text = BANNER
    line = et.SubElement(d, "Placemark")
    et.SubElement(
        line, "name"
    ).text = "Sampled barycentric line at zero height. No moon position."
    coords = [f"{v['east_deg']},{v['north_deg']:.6f},0" for v in points]
    et.SubElement(et.SubElement(line, "LineString"), "coordinates").text = " ".join(
        coords
    )
    for row, coord in zip(points, coords, strict=True):
        p = et.SubElement(d, "Placemark")
        et.SubElement(
            p, "name"
        ).text = (
            f"Simulated {row['kind']} | {row['east_deg']} E | {row['nominal_utc']} UTC"
        )
        et.SubElement(p, "description").text = (
            BANNER + " Approximate land mask: " + row["mask"] + "."
        )
        et.SubElement(et.SubElement(p, "Point"), "coordinates").text = coord
    et.indent(root)
    return et.tostring(root, encoding="utf-8", xml_declaration=True) + b"\n"


def assets():
    points = grid()
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=NAMES, lineterminator="\n")
    writer.writeheader()
    writer.writerows(points)
    header = (ROOT / "field/frames.csv").read_bytes()
    require(
        len(header.splitlines()) == 1
        and sha256(header).hexdigest()
        == "2a2b5f473594f6dd5ea2963cae0b509d64c67731221f04016e85d232cc8a1349",
        "expected blank timing header",
    )
    contacts = (ROOT / "cadence/field23/contacts.csv").read_bytes()
    require(
        len(contacts.splitlines()) == 1
        and sha256(contacts).hexdigest()
        == "54d05158a39b8d1164b46d72514c8103ed564f4e8e1d5002e5bd429d4b8aadb4",
        "contact header",
    )
    return {
        "aeolia30.csv": output.getvalue().encode("ascii"),
        "aeolia30.kml": overlay(points),
        "timing30.csv": header,
        "contacts30.csv": contacts,
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write", action="store_true")
    opt = cli.parse_args()
    files = assets()
    for name, data in files.items():
        target = WEB / name
        if opt.write and not target.exists():
            target.write_bytes(data)
        require(target.read_bytes() == data, "different public file " + name)
    print("14 simulated references, no access or deployments. ABSTAIN")
