"""Compare every coordinate, decision and timestamp across the public packet."""

import csv
import io
import re
import unittest
from xml.etree import ElementTree as xml

from . import north_page as guide
from . import north_table as table


class Assets(unittest.TestCase):
    def test_route(self):
        files = table.assets()
        for name, raw in files.items():
            self.assertEqual(raw, (table.WEB / name).read_bytes())
        kml = xml.fromstring(files["aeolia23.kml"])
        coords = [t.text for t in kml.findall(".//{*}Point/{*}coordinates")]
        self.assertEqual(
            kml.find(".//{*}LineString/{*}coordinates").text.split(), coords
        )
        self.assertEqual(len(coords), 14)
        self.assertEqual(len(files["timing23.csv"].splitlines()), 1)
        html = (table.WEB / "aeolia23.html").read_text()
        self.assertEqual(guide.contents()[0].decode(), html)
        self.assertIn((table.WEB / "moving.css").read_text(), html)
        self.assertNotRegex(html, r"(?i)<link\s|@import\s|url\s*\(|<script[^>]+src=")
        ids = re.findall(r' id="([^"]+)"', html)
        self.assertEqual(len(set(ids)), len(ids))
        self.assertEqual(
            re.findall(r'<option value="([0-9]+)"', html), list(map(str, range(14)))
        )
        self.assertEqual(re.findall(r'<option value="([0-9]+)" selected', html), ["7"])
        for path in re.findall(r'href="([^"]+)"', html):
            if not path.startswith("https://"):
                self.assertTrue((table.WEB / path).is_file())
        rows = list(csv.DictReader(io.StringIO(files["aeolia23.csv"].decode())))
        self.assertEqual(sum(r["kind"] == "alternate" for r in rows), 3)
        out = re.findall(r'<tr data-alt="(true|false)">(.*?)</tr>', html)
        markers = re.findall(
            r'<g id="tick[0-9]+" transform="translate\(([0-9.]+) ([0-9.]+)\)"', html
        )
        for r, (alt, line), location, marker in zip(
            rows, out, coords, markers, strict=True
        ):
            lat, lon = float(r["north_deg"]), -float(r["west_deg"])
            self.assertTrue(43 <= lat <= 45 and -105 <= lon <= -95)
            self.assertEqual([float(v) for v in location.split(",")], [lon, lat, 0])
            self.assertEqual((r["deployment"], r["decision"]), ("SIMULATED", "ABSTAIN"))
            self.assertEqual(r["event"], "111927")
            self.assertEqual(r["crossing_utc"], "2026-12-23T" + r["nominal_utc"] + "Z")
            self.assertEqual(alt == "true", r["kind"] == "alternate")
            self.assertEqual(
                re.findall("<td>(.*?)</td>", line),
                [
                    r["west_deg"] + "°",
                    f"{lat:.5f}°",
                    r["nominal_utc"],
                    f"{float(r['target_floor_deg']):.2f}°",
                    f"−{-float(r['sun_ceiling_deg']):.2f}°",
                ],
            )
            a, b = map(float, marker)
            self.assertAlmostEqual((a - 74) / 53 - 105, lon, places=5)
            self.assertAlmostEqual((220 - b) / 735 + 43.6, lat, places=5)
        self.assertFalse(
            re.search(r"\b(?:localStorage|XMLHttpRequest|fetch|sendBeacon)\b", html)
        )
        self.assertNotIn("<form", html)
        self.assertIn("07:12:45", html)
        self.assertIn("07:18:15", html)
        self.assertNotIn("3378935816413954176", html)
        self.assertIn("3379109745411574528", html)
