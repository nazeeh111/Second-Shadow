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

    def handle_starttag(self, tag, attrs):
        if tag == "circle":
            self.n += 1
        for k, v in attrs:
            if k in ("href", "src") and not v.startswith("https:"):
                assert (base / v).is_file(), v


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
for mark in marks[:18]:
    row = byid[mark.findtext("{*}name").split()[0]]
    assert (
        mark.findtext("{*}Point/{*}coordinates")
        == row["lon_E"] + "," + row["lat_N"] + ",0"
    )
    assert row["nominal_UTC"] in html
for r in json.loads((base / "gaia/scales.json").read_text())["sources"].values():
    file = base / "gaia" / r["url"].split("/")[-1]
    if file.exists():
        assert hashlib.sha256(file.read_bytes()).hexdigest() == r["sha256"]
        print("Verified", file.name)
print("Verified packet links, grid, KML, nominal times")
