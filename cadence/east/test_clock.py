"""Check extremal examples, location signs, time padding and a continuous outer box."""

import copy
import json
import math
import random
import unittest
from fractions import Fraction as Q

from .. import visibility as table
from . import check_clock as witness
from . import clock


class Board(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = json.loads(clock.OUT.read_bytes())

    def test_order_and_epoch(self):
        expected = witness.run()
        self.assertEqual(
            expected["common_symmetric_epoch_limit_us"], (1171364, 1171365)
        )
        self.assertEqual(self.report["duration_s"], 330)
        self.assertEqual(self.report["utc"], ["15:54:45", "16:00:15"])
        for t, early, k in [(-18, True, 1171364), (51, False, 1171365)]:
            lat, lon, h, _ = witness.critical(early)
            _, high = witness.position(t, lat, lon, h, Q(-k if early else k, 10**6))
            self.assertLess(high, 0)
        p = witness.position(51, 23, 112, 4000, Q(1171364, 10**6))
        self.assertGreater(p[0], 0)

    def test_invalid_certificate(self):
        for key, bad in [
            ("utc", ["15:55:00", "16:00:15"]),
            ("utc", ["15:54:45", "16:00:00"]),
            ("minimum_margin_s", [120, 121]),
            ("event", 111927),
            ("field_credit", True),
            ("star", "3379109745411574528"),
            ("fixed_endpoints_mm", [-50000000, 10000000]),
        ]:
            m = copy.deepcopy(self.report)
            m[key] = bad
            if key == "utc":
                m["duration_s"] = 315
            with self.assertRaises(ValueError):
                witness.verify(m)
        m = copy.deepcopy(self.report)
        m["witnesses"]["start"]["bounds_us"][0] += 1
        with self.assertRaises(ValueError):
            witness.verify(m)

    def test_samples_are_inside(self):
        g = random.Random(111934)
        low, high = self.report["range_us"]
        for _ in range(4096):
            lat = g.uniform(23, 25)
            lon = g.uniform(112, 122)
            altitude = g.uniform(-0.1, 4)
            offset = g.uniform(-0.5, 0.5)
            phi = math.radians(lat)
            h = 6378.137 / math.sqrt(1 - 0.00669437999014 * math.sin(phi) ** 2)
            rho = (h + altitude) * math.cos(phi)
            z = (h * (1 - 0.00669437999014) + altitude) * math.sin(phi)
            t = 0
            d = math.radians(float(clock.DEC))
            a = math.radians(1.08)
            base = math.radians(float(clock.ORIGIN) + lon)
            for _ in range(13):
                hour = base + math.radians(360.98564736629) * t / 86400
                east = rho * math.sin(hour)
                north = z * math.cos(d) - rho * math.cos(hour) * math.sin(d)
                t = offset + (north * math.sin(a) - east * math.cos(a)) / 14.95
            self.assertLessEqual(low, t * 1e6)
            self.assertLessEqual(t * 1e6, high)

    def test_historical_table(self):
        track = table.elements()["gm30"]
        for meridian in [112, 117, 122]:
            latitude = table.latitude(track, meridian)
            midpoint, _ = table.intercept(track, latitude, meridian)
            lo, hi = clock.fixed((Q(str(latitude)), meridian, 0, 0))
            self.assertLessEqual(lo, midpoint * 1e6)
            self.assertLessEqual(midpoint * 1e6, hi)

    def test_forbidden_locations(self):
        for site in [
            (25, 123, 0, 0),
            (26, 117, 0, 0),
            (24, 115, 4001, 0),
            (23, 122, 40, Q("0.51")),
        ]:
            with self.assertRaises(ValueError):
                clock.fixed(site)
