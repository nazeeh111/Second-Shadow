"""Falsification controls for an isolated instant and a regional altitude screen."""

import copy
import unittest
from fractions import Fraction as Q

from . import precision as p
from . import visibility as v


class Boundary(unittest.TestCase):
    def test_time_sensitive_orbit(self):
        _, d, dt = p.sources()
        old = p.boundary(d["witness"], 0)
        new = p.boundary(d["witness"], dt)
        self.assertEqual(new, [2389, 888, 736, 1774833])
        self.assertEqual(old[1], -5158)
        self.assertEqual(old[:1] + old[2:], new[:1] + new[2:])
        self.assertLess(min(p.boundary(d["witness"], Q(1, 2))), 0)
        bad = copy.deepcopy(d["witness"])
        bad["seconds"][0] = -746
        with self.assertRaises(ValueError):
            p.boundary(bad, dt)
        bad["seconds"][0] = -744
        self.assertLess(min(p.boundary(bad, dt)), 0)

    def test_disconnected_visibility(self):
        rows = v.read()
        chosen = [
            int(r["lon_E"])
            for r in rows
            if r["event"] == "gm30"
            and r["kind"] == "reference"
            and r["dark30"] == "pass"
            and r["lon_E"] != "8.25"
        ]
        self.assertEqual(v.runs(chosen), [[-180, -178], [56, 179]])
        self.assertEqual(v.runs([8.25, 8, 9, 11]), [[8, 9], [11, 11]])

    def test_screen(self):
        rows = v.read()
        self.assertEqual(len(rows), 1139)
        self.assertEqual(
            len({(r["event"], r["lon_E"], r["kind"]) for r in rows}), len(rows)
        )
        strict = set()
        loose = set()
        for r in rows:
            self.assertEqual((r["deployment"], r["field"]), ("NONE", "ABSTAIN"))
            for label, target in (("dark30", strict), ("twilight20", loose)):
                if r[label] == "pass":
                    target.add((r["event"], r["kind"], float(r["lon_E"])))
        self.assertLess(strict, loose)
        self.assertIn(("gm23", "reference", -100), strict)
        self.assertNotIn(("gm23", "reference", 8), loose)
        self.assertEqual(sum(k != "reference" for d, k, x in strict), 56)
        self.assertEqual(
            [
                sum(n == d and k == "reference" for n, k, x in strict)
                for d in ("gm21", "gm23", "gm30")
            ],
            [138, 136, 127],
        )
        self.assertEqual(v.outcome(30, -19, (30, -18)), "withhold")
        self.assertEqual(v.outcome(31, -18, (30, -18)), "withhold")

    def test_existing_points_cannot_be_reused(self):
        for d, _, _, _, y, lo, sun, highest in v.fixed_times():
            if d == "gm21":
                self.assertGreater(lo - v.STEP * v.RATE / 2, 60)
                self.assertLess(sun + v.STEP * v.RATE / 2, -58.9)
            else:
                self.assertGreater(abs(y), 2616)
                self.assertLess(highest + v.STEP * v.RATE / 2, 6.2)

    def test_invisible_crossings_remain_visible_to_the_audit(self):
        hidden = [r for r in v.read() if float(r["star_floor_deg"]) <= 0]
        self.assertTrue(hidden)
        self.assertTrue(
            all(x["dark30"] == x["twilight20"] == "withhold" for x in hidden)
        )
