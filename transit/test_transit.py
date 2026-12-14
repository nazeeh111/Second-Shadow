"""Numerical stress tests, independent of the rational proof, plus negative controls."""

import csv
import io
import itertools
import math
import unittest
from copy import deepcopy
from fractions import Fraction as Q
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch

import geometry

from . import check, earth, layout


def track(a, p, q, azimuth, direction):
    theta = 2 * math.pi / (p * 3600)
    r = math.sqrt(a * a - q * q)
    x0 = r * math.cos(azimuth)
    # Orthogonal unit tangents (-sin,0,cos) and (-q cos,r,-q sin)/a.
    x1 = -a * math.cos(direction) * math.sin(azimuth) - q * math.sin(
        direction
    ) * math.cos(azimuth)
    y1 = r * math.sin(direction)

    def position(t):
        u, v = math.cos(theta * t), math.sin(theta * t)
        return x0 * u + x1 * v, q * u + y1 * v

    return position


def residual(point, moon, dx, dy, sx):
    lat, lon = point
    t = -30.0
    for _ in range(6):
        x, y, _ = geometry.plane(lat, lon, t)
        t -= (x + sx - moon(t)[0] - dx) / 14.8
    x, y, _ = geometry.plane(lat, lon, t)
    p, q = moon(t)
    if abs(x + sx - p - dx) > 1e-5 or not -42 < t < -18:
        raise ValueError("crossing diagnostic")
    return abs(y - q - dy) + 0.05


class TestTransit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.event, cls.doc, cls.buf = check.read()
        cls.rows = list(csv.DictReader(io.StringIO(cls.buf.decode())))

    def test_changed_ellipsoid(self):
        original = Path.read_bytes

        def change(path):
            value = original(path)
            if path == check.ROOT / "geometry.py":
                self.assertIn(b"6378.137", value)
                return value.replace(b"6378.137", b"6380.137")
            return value

        with (
            patch.object(Path, "read_bytes", change),
            self.assertRaisesRegex(ValueError, "changed geometry"),
        ):
            check.read()
        self.assertEqual(check.read(), (self.event, self.doc, self.buf))

    def test_arithmetic(self):
        self.assertLess(earth.PI.lo, Q("3.141592653589793238462"))
        self.assertGreater(earth.PI.hi, Q("3.141592653589793238463"))
        for deg in (0, 1, 7, 29, 52):
            s, c = earth.trig(deg * earth.RAD)
            self.assertLessEqual((s * s + c * c - 1).mag(), Q(1, 10**16))
            self.assertAlmostEqual(float(s.lo), math.sin(math.radians(deg)), 14)
            self.assertAlmostEqual(float(c.hi), math.cos(math.radians(deg)), 14)
        with self.assertRaises(ValueError):
            earth.interval(0.2)
        with self.assertRaises(ValueError):
            earth.interval(-2, 2).sqrt()

    def test_coordinates(self):
        data = layout.generate()
        self.assertEqual(data["simulated.csv"], self.buf)
        groups, sites = check.inputs(self.event, self.doc, self.buf)
        self.assertEqual(list(map(len, groups.values())), [5, 6])
        for row in self.rows:
            t, y, _ = geometry.local(float(row["lat_N"]), float(row["lon_E"]))
            z = sites[row["ID"]]
            self.assertLess(abs(t - float(z["t"].lo)), 1e-5)
            self.assertLess(abs(y - float(z["y"].lo)), 1e-5)

    def test_all_losses(self):
        result = check.analyze(self.event, self.doc, self.buf)
        self.assertEqual(result["one_per_pair_masks"], 2048)
        self.assertEqual(result["single_loss_checks"], 22)
        self.assertEqual(result["exposure"]["full_exposures"], 8)
        self.assertFalse(result["exposure"]["sensitivity_earned"])
        for index, (a, b) in enumerate(self.doc["columns"]):
            item = result["deletions"][a]
            self.assertEqual(item["removed"], item["both_out"])
            self.assertEqual(item["removed"]["conditional_upper"], "1")
            self.assertEqual(
                item["removed"]["uncovered_witnesses_km"],
                [self.doc["lower_bound_witnesses_km"][index]],
            )
            self.assertEqual(item["with_" + b]["conditional_upper"], "1/25")

    def test_moves_in_the_same_orbit(self):
        locations = {r["ID"]: (float(r["lat_N"]), float(r["lon_E"])) for r in self.rows}
        count = 0
        for lo, hi, cap, n in check.SUPPORT.values():
            selected = self.doc["columns"][:5] if hi < 0 else self.doc["columns"][5:]
            for a, p, y0, angle, direction, dx, dy in itertools.product(
                (100, 126),
                (14, 15),
                (lo, (lo + hi) / 2, hi),
                range(4),
                range(4),
                (-10, 10),
                (-1, 1),
            ):
                moon = track(a, p, y0, angle * math.pi / 2, direction * math.pi / 2)
                # In each case one pair must work regardless of the choice
                # of meridian or the direction of the independent errors.
                worst = min(
                    max(
                        residual(locations[k], moon, dx, dy, ex)
                        for k in group
                        for ex in (-0.05, 0.05)
                    )
                    for group in selected
                )
                self.assertLess(worst, 1.0)
                count += 1
        self.assertEqual(count, 1536)

    def test_packed_orbits(self):
        passed = 0
        for h, pair in zip(
            self.doc["lower_bound_witnesses_km"], self.doc["columns"], strict=True
        ):
            a, b = (-91, -85) if h < 0 else (65, 73)
            q = max(a, min(b, h))

            def orbit(t, normal=q):
                return (
                    100 * math.sin(math.pi * t / 25200),
                    normal * math.cos(math.pi * t / 25200),
                )

            for row in self.rows:
                value = residual(
                    (float(row["lat_N"]), float(row["lon_E"])), orbit, 0, h - q, 0
                )
                self.assertEqual(value <= 1, row["ID"] in pair)
                passed += 1
        self.assertEqual(passed, 242)

    def test_fail_closed(self):
        for key, value in (
            ("field", "REJECT"),
            ("observations", 1),
            ("conditional_bound", "1/100"),
            ("record_stop", "2026-12-21T00:38:10Z"),
            ("full", self.doc["full"][1:]),
            ("lower_bound_witnesses_km", [0] * 11),
        ):
            with self.assertRaises(ValueError):
                check.analyze(self.event, {**self.doc, key: value}, self.buf)
        for old, new in (
            (b"49.116486", b"49.117486"),
            (b"SIMULATED", b"OBSERVED"),
            (b"00:37:45.667", b"00:37:45.670"),
            (b"AS1", b"BS1"),
        ):
            wrong = self.buf.replace(old, new, 1)
            with self.assertRaises(ValueError):
                check.analyze(
                    self.event,
                    {**self.doc, "sites_sha256": sha256(wrong).hexdigest()},
                    wrong,
                )

    def test_broken_spacing(self):
        groups, points = check.inputs(self.event, self.doc, self.buf)
        broken = deepcopy(points)
        for name, delta in (("AN1", ".05"), ("AN3", ".20"), ("BN6", "-.05")):
            broken = deepcopy(points)
            broken[name]["y"] += Q(delta)
            with self.assertRaisesRegex(ValueError, "uncertified gap"):
                check.proof("north", groups["north"], broken)
