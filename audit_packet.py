import csv
import hashlib
import json
import re
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path

base = Path(__file__).resolve().parent


class Sheet(HTMLParser):
    def __init__(self):
        super().__init__()
        self.n = 0
        self.body = False
        self.rows = []
        self.links = []
        self.cell = False

    def handle_starttag(self, tag, attrs):
        if tag == "tbody":
            self.body = True
        if self.body and tag == "tr":
            self.rows.append([])
        if self.body and tag in ("th", "td"):
            self.cell = True
            self.rows[-1].append("")
        if self.body and tag == "a":
            self.links.append(dict(attrs)["href"])
        if tag == "circle":
            self.n += 1
        for k, v in attrs:
            if k in ("href", "src") and not v.startswith("https:"):
                assert (base / v).is_file(), v

    def handle_endtag(self, tag):
        if tag in ("th", "td"):
            self.cell = False
        if tag == "tbody":
            self.body = False

    def handle_data(self, data):
        if self.cell:
            self.rows[-1][-1] += data


s = Sheet()
html = (base / "observe.html").read_text()
s.feed(html)
assert s.n == 9
for v in re.findall("<svg.*?</svg>", html):
    ET.fromstring(v)
tree = ET.parse(base / "map.kml")
marks = tree.findall(".//{*}Placemark")
assert len(marks) == 21
with (base / "sites.csv").open() as f:
    byid = {r["ID"]: r for r in csv.DictReader(f)}
assert len(s.rows) == 9 and len(s.links) == 18
for i, mark in enumerate(marks[:18]):
    row = byid[mark.findtext("{*}name").split()[0]]
    assert (
        mark.findtext("{*}Point/{*}coordinates")
        == row["lon_E"] + "," + row["lat_N"] + ",0"
    )
    pair, site = divmod(i, 2)
    offset, *values = s.rows[pair]
    assert len(values) == 4
    assert row["ID"] == "AB"[site] + offset.removesuffix(" km")
    lat, lon = row["lat_N"], row["lon_E"]
    assert values[2 * site : 2 * site + 2] == [f"{float(lat):.5f}°", row["nominal_UTC"]]
    assert (
        s.links[i]
        == f"https://www.openstreetmap.org/?mlat={lat}&mlon={lon}#map=15/{lat}/{lon}"
    )
for r in json.loads((base / "gaia/scales.json").read_text())["sources"].values():
    file = base / "gaia" / r["url"].split("/")[-1]
    if file.exists():
        assert hashlib.sha256(file.read_bytes()).hexdigest() == r["sha256"]
        print("Verified", file.name)
print("Verified packet links, grid, KML, nominal times")
