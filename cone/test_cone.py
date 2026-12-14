"""Adversarial checks on the continuous all-phase certificate."""

import copy
import unittest
from fractions import Fraction as Q
from hashlib import sha256
from unittest.mock import patch

from . import check as v
from . import model as m


class Conditional(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.event, cls.cert, cls.data = v.read()

    def test_population(self):
        result = v.verify(self.event, self.cert, self.data)
        self.assertEqual((result["minimum"], result["one_fixed_loss"]), (114, 228))
        self.assertEqual(len(result["branches"]), 8)
        self.assertEqual(result["deletions"]["survive_full_single"], 228)
        self.assertEqual(result["deletions"]["paired_failed"], 114)
        self.assertEqual(result["field"], "ABSTAIN")
        self.assertIs(result["exposures"]["calibrated_sensitivity"], False)
        self.assertGreaterEqual(result["upper"]["CB"]["spacing_slack_mm"], 702)
        self.assertEqual(result["witness"]["incompatible"], 114)

    def test_placement(self):
        for before, after, reason in (
            (b"48.956191", b"48.957191", "nominal"),
            (b"CA001", b"CA002", "identity"),
            (b"SIMULATED", b"CONFIRMED", "identity"),
            (b"00:37:45.538", b"00:37:45.539", "nominal"),
            (b"-107.26000", b"-107.26010", "height"),
        ):
            with self.subTest(reason=reason):
                data = self.data.replace(before, after, 1)
                self.assertNotEqual(self.data, data)
                d = dict(self.cert, table_sha256=sha256(data).hexdigest())
                with self.assertRaisesRegex(ValueError, reason):
                    v.verify(self.event, d, data)

    def test_witness(self):
        for k in ("time", "clamp", "shift", "gap"):
            d = copy.deepcopy(self.cert)
            heights = d["witness_heights_mm"]
            if k == "time":
                d["witness_time_s"] = -31
            elif k == "clamp":
                d["witness_clamp_mm"] = 98_170_000
            elif k == "shift":
                heights[-1] += 1
            else:
                heights[30] = heights[29] + 1_900_000
            with self.subTest(k=k), self.assertRaises(ValueError):
                v.packing(d)

    def test_no_promotions(self):
        for key, value in (
            ("field", "EXCLUDE"),
            ("observations", 1),
            ("threshold", "1/10"),
            ("conditional_miss", "0.03"),
            ("simulated_only", False),
        ):
            with self.assertRaisesRegex(ValueError, "scope"):
                v.verify(self.event, {**self.cert, key: value}, self.data)

    def test_rotation(self):
        for key, value in (("speed_kms", "14.50"), ("apparent_hms", [6, 0, 0])):
            with self.assertRaises(ValueError):
                m.track({**self.event, key: value})
        with patch.object(m, "R", Q("98.85")), self.assertRaises(ValueError):
            m.physical()
        with patch.object(m, "V", Q(".0244")), self.assertRaises(ValueError):
            m.physical()

    def test_continuous_support(self):
        self.assertLess(v.end_envelope(), Q("108.201"))
        self.assertGreater(v.end_envelope(), Q("108.199"))
        with patch.object(m, "A", m.R), self.assertRaisesRegex(ValueError, "endpoint"):
            v.end_envelope()
