"""Continuum checks and explicit counterexamples for the scalar planning screen."""

import json
import math
import unittest
from fractions import Fraction as Q

from . import check, solve


class Measurement(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.table = json.loads(solve.RESULT.read_bytes())
        cls.models = check.models(check.sources(), True)

    def test_strict_endpoints_and_timestamp(self):
        # The exact open endpoints of this artificial orbit are integer.
        self.assertEqual(
            solve.bands(Q(1, 4), Q(8000), Q(8000), 900, 6000), [[3602, 4398]]
        )
        self.assertEqual(solve.stamp(900), "2026-12-30T15:42:13Z")
        self.assertEqual(solve.stamp(129600), "2026-12-29T03:57:13Z")
        self.assertEqual(
            solve.allowed((Q(2), Q(2)), Q(1, 2), Q(5), Q(50000), Q(50000), 0, 3), []
        )
        self.assertIsNone(
            solve.allowed((Q(2), Q(2)), Q(1, 2), Q(5), Q(50000), Q(50000), 0, 11)
        )

    def test_period_interior_matters(self):
        # A 5000 s lead at either end of the period range would look safe.
        # A 20000 s orbit at the same lead turns by exactly a quarter.
        args = (Q(4), Q(4)), Q(1, 4), Q(25)
        for period in map(Q, (10000, 30000)):
            intervals = solve.allowed(*args, period, period, Q(0), 100)
            self.assertTrue(any(x <= 5000 <= y for x, y in intervals))
        full = solve.allowed(*args, Q(10000), Q(30000), Q(0), 100)
        self.assertFalse(any(x <= 5000 <= y for x, y in full))
        self.assertFalse(check.supports(Q(10000), Q(25), 100, Q(0), Q(1, 2)))

    def test_edge_on_realization(self):
        # Construct a relative position and orthogonal velocity in a vertical
        # plane. Both have length A after velocity is divided by mean motion.
        # No projected direction is inferred from the catalogue.
        for key in ("GM1.1", "GM2.1", "DR4.1.area_equivalent.1"):
            a2, h2, p, q = self.models[key]
            a = math.sqrt(a2)
            h = math.sqrt(h2) + 1.6
            for floor in (50, 70, 75):
                for first, last in check.intervals((a2, h2, p, q), floor, Q("1.6")):
                    for lead in (first - 1, first, last, last + 1):
                        if not check.LO <= lead <= check.HI:
                            continue
                        phase1, phase2 = 2 * (lead - 601) / q, 2 * (lead + 601) / p
                        nearest = round((phase1 + phase2) / 2)
                        self.assertTrue(phase2 - phase1 < 1)
                        worst = max((phase1, phase2), key=lambda k: abs(k - nearest))
                        shift = math.pi * float(worst - nearest)
                        self.assertLess(abs(shift), math.pi / 2)
                        x = max(floor, a * math.sin(abs(shift)))
                        z = math.sqrt(max(0, a * a - x * x))
                        u = -math.copysign(z, shift)
                        w = math.copysign(x, shift)
                        self.assertAlmostEqual(x * u + z * w, 0, places=8)
                        projection = abs(x * math.cos(shift) + u * math.sin(shift))
                        self.assertGreater(abs(projection - h), 1e-8)
                        self.assertEqual(
                            projection > h, first <= lead <= last, (key, lead)
                        )

    def test_global_and_group_status(self):
        tab = self.table["runs"]
        windows = tab["expanded"]["70"]["1600"]["groups"]
        self.assertEqual(len(windows["GM2.1 only"]["windows"]), 6)
        self.assertEqual(len(windows["DR4"]["windows"]), 3)
        self.assertEqual(
            windows["small GaiaMoons"]["windows"],
            [[900, 1126, "2026-12-30T15:38:27Z", "2026-12-30T15:42:13Z"]],
        )
        self.assertTrue(windows["all"]["all_retained"])
        self.assertEqual(windows["all"]["windows"], [])
        self.assertIsNone(tab["central"]["1000"]["0"]["groups"]["all"]["windows"])
        self.assertEqual(
            tab["expanded"]["300"]["1600"]["groups"]["all"]["compatible"],
            ["GM1.2", "GM3.2"],
        )
        self.assertEqual(self.table["decision"], "ABSTAIN")
        self.assertIs(self.table["field_credit"], False)

    def test_repeated_solutions_do_not_vote(self):
        for panel in self.table["runs"].values():
            for d in panel.values():
                for gap in d.values():
                    labels = gap["labels"]
                    self.assertEqual(len(labels), 16)
                    for suffix in ("1", "2"):
                        for x, y in ((1, 3), (2, 4)):
                            self.assertEqual(
                                labels[f"GM{x}." + suffix], labels[f"GM{y}." + suffix]
                            )
                    self.assertEqual(len(gap["groups"]), 4)
        self.assertEqual(
            solve.intersect([[[1, 1500]], [[900, 1500]], [[900, 1500]]]), [[900, 1500]]
        )

    def test_raw_tamper(self):
        original = solve.RESULT.read_bytes()
        self.assertIn(b'"measurements":0', original)
        with self.assertRaisesRegex(ValueError, "window mismatch"):
            check.verify(original.replace(b'"measurements":0', b'"measurements":1'))
