"""Adversarial certificate checks, source precision and a direct fixed-pole comparison."""

import json
import math
import random
import unittest
from copy import deepcopy
from fractions import Fraction as F

from . import check, geometry

BASE = check.BASE
YES = "DR4.1.primary.2"


def overlap(n, psi, delta, cap, h):
    """Project both sight lines onto a plane with unit normal n, in radians."""
    p = (n[1], -n[0], 0)
    size = math.hypot(*p)
    u = [a / size for a in p] if size else [1.0, 0.0, 0.0]
    v = [
        n[(j + 1) % 3] * u[(j + 2) % 3] - n[(j + 2) % 3] * u[(j + 1) % 3]
        for j in range(3)
    ]
    arcs = []
    for shift, epoch in ((0, 0), (psi, delta)):
        a, b = [math.cos(shift) * x[0] + math.sin(shift) * x[1] for x in (u, v)]
        if math.hypot(a, b) < math.cos(cap):
            return 0.0
        w = math.acos(math.cos(cap) / math.hypot(a, b)) - h
        if w <= 0:
            return 0.0
        c = (math.atan2(b, a) - epoch) % math.pi
        arcs.append((c - w, c + w))
    (s, t), (j, k) = arcs
    return (
        sum(max(0, min(t, k + d) - max(s, j + d)) for d in (-math.pi, 0, math.pi))
        / math.pi
    )


class Joint(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads((BASE / "joint.json").read_bytes())

    def test_controls(self):
        cases = []
        for name, value in (
            ("decision", "REJECT"),
            ("field_verified", True),
            ("elapsed_tenths_s", 8495537),
            ("sightline_separation_deg", [2198358424000, 2198358424001]),
        ):
            cases.append({**self.data, name: value})
        for key, value in (
            ("one_window", [0, 0]),
            ("advance_mod_pi", [0, 1]),
            ("nearest_half_turns", 32),
            ("joint_maximum_full_containment", [6356000000, 6356000001]),
            ("reverse_coplanar", [70576852808, 70576852809]),
            ("veto_by_containment", False),
        ):
            r = deepcopy(self.data)
            r["records"][YES][key] = value
            cases.append(r)
        m = deepcopy(self.data)
        m["records"].pop("DR4.2.area_equivalent.1")
        cases.append(m)
        s = deepcopy(self.data)
        s["sensitivity_DR4_1_long"]["common_inner_interval"][0] -= 2
        s["sensitivity_DR4_1_long"]["floor"] += 2
        cases.append(s)
        for i, bad in enumerate(cases):
            with self.subTest(index=i), self.assertRaises(ValueError):
                check.verify(bad)

    def test_orientation(self):
        r = self.data["records"][YES]
        a = math.radians(2.1983584247112)
        p = 14.293 * 3600
        d = 2 * math.pi * 849553.8 / p
        cap = math.asin(0.8519 / 4.32)
        h = 2 * math.pi * 600 / p
        args = (a, d, cap, h)
        for pole, term in (
            ((0, 0, 1), "joint_maximum_full_containment"),
            ((0, 0, -1), "reverse_coplanar"),
        ):
            val = overlap(pole, *args) * 10**12
            self.assertLessEqual(r[term][0], val)
            self.assertGreaterEqual(r[term][1], val)
        # A falsification test only. The analytic triangle argument supplies the upper bound.
        rng = random.Random(396)
        seen = 0
        for _ in range(2000):
            n = [rng.uniform(-1, 1) for _ in range(3)]
            w = overlap([x / math.hypot(*n) for x in n], *args)
            self.assertLessEqual(w, r["joint_maximum_full_containment"][1] / 10**12)
            seen += w > 0
        self.assertGreater(seen, 100)

    def test_phase_conservation(self):
        doc = self.data
        r = doc["records"][YES]
        self.assertLess((r["one_window"][1] / 10**12) ** 2, 0.01)
        self.assertGreater(r["joint_maximum_full_containment"][0], 10**12 // 20)
        self.assertGreater(check.verify(doc), F(1, 20))
        for i in (1, 2):
            for j in (1, 2):
                self.assertEqual(
                    doc["records"][f"DR4.{i}.primary.{j}"],
                    doc["records"][f"DR4.{i}.area_equivalent.{j}"],
                )

    def test_outside_the_slip_box(self):
        q = tuple(F(z, 180 * 10**12) for z in self.data["sightline_separation_deg"])
        r = geometry.pair(
            F("0.8519") / F("4.32"), F("14.293") * 3600, F("849553.8") + 530, F(600), q
        )
        self.assertFalse(r["veto_by_containment"])
        self.assertTrue(r["worst_phase_miss_is_one_witnessed"])
        self.assertEqual(r["joint_maximum_full_containment"][0] // 1000000, 49976)

    def test_unsupported_regime(self):
        with self.assertRaises(ValueError):
            geometry.pair(F(1, 5), F(1), F(1), F(0), (F(1, 40), F(1, 40)))


if __name__ == "__main__":
    unittest.main()
