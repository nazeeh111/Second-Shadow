"""Test thresholds, model multiplicity and every consequence of a null."""

import copy
import unittest
from fractions import Fraction as F

from . import check as c
from . import forecast as f


class Field(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = c.validate()

    def test_bound_unchanged(self):
        self.assertEqual(
            self.doc["whole_branch_recording_padded"]["uniform_lower_ppb"], 50775579
        )
        self.assertEqual(
            self.doc["witness_72_km_ppb"]["wide_padded"], [109998285, 109998286]
        )
        self.assertEqual(self.doc["station_minimum"], None)
        self.assertEqual(len(self.doc["nominal_ppb"]), 16)

    def test_changed_outcome(self):
        for field, wrong in [
            ("null_action", "EXCLUDE"),
            ("station_minimum", 0),
            ("exclusions", ["GM2.1"]),
            ("event", 111927),
            ("period_h", "14.72"),
        ]:
            with self.assertRaises(ValueError):
                c.verify_record({**self.doc, field: wrong})
        short = copy.deepcopy(self.doc)
        del short["inputs"]["field/primary-plan.md"]
        with self.assertRaises(ValueError):
            c.verify_record(short)

    def test_false_pole_limit(self):
        gap = F("17.55")
        t = F("14.27")
        r = F("139.33")
        bounds = f.critical(gap, r, t, F(331))
        c.threshold(bounds, gap, r, t)
        for change in (-10, 1):
            with self.assertRaises(ValueError):
                c.threshold([v + change for v in bounds], gap, r, t)

    def test_tilt_and_range(self):
        gap = F("17.55")
        axis = F("139.33")
        period = F("14.27")
        record = self.doc["whole_branch_recording_padded"]
        for m in (
            {"uniform_lower_ppb": 50000000},
            {"uniform_lower_ppb": 50775580},
            {"worst_phase_miss_ppb": 0},
        ):
            with self.assertRaises(ValueError):
                c.tilt({**record, **m}, gap, axis, F(331), period, F(".07"), F(".10"))
        with self.assertRaises(ValueError):
            f.v.tilted(gap / axis, period, F(".08"), F(".10"), F(331))
