"""Regenerate the 14 public geometric references, a KML overlay and a clock template."""

import argparse
import csv
import io
import json
import math
from datetime import timedelta
from hashlib import sha256
from xml.etree import ElementTree as et

from . import north as n
from . import north_check as independent
from . import visibility as sky

ROOT = n.HERE.parent
WEB = ROOT / "docs"
START, END = -164.8, 165.2
REFS = (105, 104.75, 104, 103, 102, 101, 100.25, 100, 99, 98, 97, 96, 95.25, 95)
ALT = {104.75: 105, 100.25: 100, 95.25: 95}
TITLE = "(396) Aeolia | 23 December 2026 | simulated references"
NAMESPACE = "http://www.opengis.net/kml/2.2"
BANNER = (
    "ABSTAIN. Nominal system reference only. No confirmed site, access or observer."
)
NAMES = (
    "event",
    "crossing_utc",
    "west_deg",
    "north_deg",
    "kind",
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
    raw = n.OUT.read_bytes()
    require(n.formatted() == raw, "clock report")
    result = json.loads(raw)
    independent.proof(result)
    require(
        result["utc"] == ["07:12:45", "07:18:15"] and result["duration_s"] == 330,
        "clock interval",
    )
    data = sky.OUT.read_bytes()
    require(
        sha256(data).hexdigest()
        == "35fac3514fc0d35c8e8c1e823d7924b89f24cc09f63e902666d524151291f7a9",
        "map source",
    )
    known = {
        -int(q["lon_E"]): q
        for q in csv.DictReader(io.StringIO(data.decode()))
        if q["kind"] == "reference"
        and q["event"] == "gm23"
        and 95 <= -float(q["lon_E"]) <= 105
    }
    require(len(known) == 11, "integer grid")
    track = sky.elements()["gm23"]
    require(
        track.epoch == n.PRINTED
        and track.when(START).strftime("%H:%M:%S") == result["utc"][0]
        and track.when(END).strftime("%H:%M:%S") == result["utc"][1],
        "epoch",
    )
    points = []
    for west in REFS:
        lon = -west
        lat = sky.latitude(track, lon)
        t, v = sky.intercept(track, lat, lon)
        require(abs(v) < 0.001 and n.LAT[0] <= lat <= n.LAT[1], "wrong reference")
        if west in known:
            row = known[west]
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
            (n.F(str(lat)),) * 2, (n.F(str(lon)),) * 2, (0, 0), (0, 0)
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
                "event": 111927,
                "crossing_utc": f"2026-12-23T{stamp}Z",
                "west_deg": west,
                "north_deg": lat,
                "kind": "alternate" if west in ALT else "reference",
                "nominal_utc": stamp,
                "target_floor_deg": low,
                "sun_ceiling_deg": high,
                "deployment": "SIMULATED",
                "decision": "ABSTAIN",
            }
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
    coords = [f"{-v['west_deg']},{v['north_deg']:.6f},0" for v in points]
    et.SubElement(et.SubElement(line, "LineString"), "coordinates").text = " ".join(
        coords
    )
    for row, coord in zip(points, coords, strict=True):
        p = et.SubElement(d, "Placemark")
        et.SubElement(
            p, "name"
        ).text = (
            f"Simulated {row['kind']} | {row['west_deg']} W | {row['nominal_utc']} UTC"
        )
        et.SubElement(p, "description").text = BANNER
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
    return {
        "aeolia23.csv": output.getvalue().encode("ascii"),
        "aeolia23.kml": overlay(points),
        "timing23.csv": header,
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
