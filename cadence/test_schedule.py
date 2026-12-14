"""Test certificate boundaries, input drift, completeness, and shared-period constraints."""

import json
import unittest
from copy import deepcopy
from fractions import Fraction as Q

from .check import HERE, verify
from .compare import encoded, forbidden, intersect, norm


class Calendar(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads((HERE / "results.json").read_bytes())

    def test_replay(self):
        self.assertEqual(encoded(), (HERE / "results.json").read_bytes())
        self.assertTrue(verify(self.data))

    def test_windings(self):
        self.assertEqual(norm(Q(7, 2)), Q(1, 2))
        self.assertEqual(norm(-Q(401, 100)), Q(1, 100))
        self.assertEqual(intersect([(0, 2)], [(2, 3)]), [(2, 2)])
        band = (Q(3, 2), Q(9, 4))
        for index in range(200):
            frequency = band[0] + index * (band[1] - band[0]) / 199
            for B in (Q(0), Q(1, 8)):
                for leak in (Q(0), Q(1, 31)):
                    pieces = forbidden(band, Q(4), B, leak)
                    ok = any(u <= frequency <= v for u, v in pieces)
                    nearest = min(abs(4 * frequency - k) for k in range(11))
                    self.assertEqual(ok, nearest <= B + leak * frequency)

    def test_tamper(self):
        for key in (
            "scope",
            "time",
            "angle",
            "threshold",
            "omit",
            "credit",
            "period",
            "counterexample",
            "timing",
            "common",
            "spurious",
            "partial",
        ):
            d = deepcopy(self.data)
            r = d["models"]["GM1.1"]
            x = d["extended"]
            if key == "scope":
                d["new_exclusion"] = True
            elif key == "time":
                d["time_tenths_s"][2] += 1
            elif key == "angle":
                d["pair_angle_degrees"]["01"] = [0, 1]
            elif key == "threshold":
                x["largest_proved_integer_half_window_s"] += 1
            elif key == "omit":
                d["models"].pop("GM4.2")
            elif key == "credit":
                r["schedules"]["01"]["positive_excess_mm"] += 1
            elif key == "period":
                r["possible_four_at_745s_h"] = []
            elif key == "counterexample":
                x["witness_0123"]["seconds"] = [-745, 745, -745, 745]
            elif key == "timing":
                x["witness_023"]["seconds"][0] = 601
            elif key == "common":
                r["schedules"]["012"]["hidden_interval"]["period_hours"] = "14.54"
            elif key == "spurious":
                r["schedules"]["01"]["disjoint"] = False
            elif key == "partial":
                d["counterexamples"]["0123"][1]["phase"] = "0"
            with self.subTest(key=key), self.assertRaises(ValueError):
                verify(d)


if __name__ == "__main__":
    unittest.main()
