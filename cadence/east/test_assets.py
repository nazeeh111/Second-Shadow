"""Compare published documents against independent spherical and land checks."""

import csv
import hashlib
import json
import math
import re
import unittest
from xml.etree import ElementTree as xml

from . import check, land, map_layer, page, table


def inside(x, y, rings):
    # Ray intersections counted by parity, independent of signed winding.
    total = 0
    for poly in rings:
        last = poly[-1]
        for point in poly:
            a, b = last
            c, d = point
            if (b > y) != (d > y) and x < a + (c - a) * (y - b) / (d - b):
                total += 1
            last = point
    return total % 2 == 1


class Offline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.records = list(
            csv.DictReader((table.WEB / "aeolia30.csv").read_text("ascii").splitlines())
        )
        cls.document = (table.WEB / "aeolia30.html").read_text("utf8")

    def test_dates(self):
        check.validate()
        body = self.document
        slots = re.findall(
            r'<g class="pick"[^>]+?transform="translate\(([0-9.]+) ([0-9.]+)\)"', body
        )
        self.assertEqual(len(slots), 14)
        links = re.findall(r'href="([^"]+)"', body)
        self.assertTrue(
            all(l.startswith("https://") or (table.WEB / l).is_file() for l in links)
        )
        self.assertIn("00:00:15 on 31 Dec", body)
        self.assertNotRegex(
            body,
            r"fetch\(|localStorage|XMLHttpRequest|<iframe|https?://[^<]*[?&]token=",
        )
        self.assertIn('aria-pressed="true" data-i="4"', body)
        self.assertEqual(len(self.records), 14)
        rings = land.read()
        root = xml.fromstring((table.WEB / "aeolia30.kml").read_bytes())
        path = [v.text for v in root.findall(".//{*}Point/{*}coordinates")]
        skip = []
        for (x, y), row, coords in zip(slots, self.records, path, strict=True):
            a, b = float(row["east_deg"]), float(row["north_deg"])
            self.assertEqual(row["deployment"], "SIMULATED")
            self.assertEqual(row["decision"], "ABSTAIN")
            self.assertEqual(
                row["crossing_utc"], "2026-12-30T" + row["nominal_utc"] + "Z"
            )
            self.assertEqual(row["event"], "111934")
            self.assertEqual(list(map(float, coords.split(","))), [a, b, 0])
            self.assertLess(abs((float(x) - 52) / 69 + 111.5 - a), 0.0001)
            self.assertLess(abs(26.25 - (float(y) - 22) / 75.5 - b), 0.0001)
            self.assertIn(row["crossing_utc"], body)
            self.assertEqual(inside(a * 1e6, b * 1e6, rings), row["mask"] == "land")
            if row["mask"] == "water":
                skip.append(a)
            self.assertGreater(float(row["target_floor_deg"]), 82)
            self.assertLess(float(row["sun_ceiling_deg"]), -80)
        self.assertEqual(skip, [118, 119, 120, 122])
        self.assertEqual(sum(r["kind"] == "alternate" for r in self.records), 3)
        for lon in page.BACKUP:
            self.assertEqual(
                {
                    r["mask"]
                    for r in self.records
                    if float(r["east_deg"]) in (lon, page.BACKUP[lon])
                },
                {"land"},
            )

    def test_blank_forms(self):
        for name in ("contacts30.csv", "timing30.csv"):
            self.assertEqual(len((table.WEB / name).read_bytes().splitlines()), 1)

    def test_fainter_source(self):
        report = json.loads((land.HERE / "offsets.json").read_bytes())
        for name in ("dr3", "dr4"):
            source = report[name]
            distance = math.hypot(source["east_arcsec"], source["north_arcsec"])
            self.assertLess(abs(distance - source["separation_arcsec"]), 0.0001)
            self.assertLess(source["east_arcsec"], 0)
            self.assertGreater(source["north_arcsec"], 0)
            self.assertTrue(0.0093 < 10 ** (-0.4 * source["delta_g"]) < 0.0094)
        x, y = re.search(
            r'id="near" cx="([0-9.]+)" cy="([0-9.]+)"', self.document
        ).groups()
        self.assertAlmostEqual((99 - float(x)) / 7.4, source["east_arcsec"], places=3)
        self.assertAlmostEqual((94 - float(y)) / 7.4, source["north_arcsec"], places=3)
        self.assertFalse(report["blend_cleared"])

    def test_truncated_shape(self):
        with self.assertRaises(ValueError):
            land.make(b"")
        self.assertEqual(
            hashlib.sha256(land.OUTPUT.read_bytes()).hexdigest(), map_layer.DIGEST
        )
        with self.assertRaises(ValueError):
            land.where([], 120, -40)
        box = [(0, 0), (1000, 0), (1000, 1000), (0, 1000), (0, 0)]
        self.assertEqual(land.select(box)[0], land.select(box)[-1])
