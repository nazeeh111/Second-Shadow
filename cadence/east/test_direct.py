"""The motion, display test and scope must survive independent replay."""

import unittest
from copy import deepcopy
from decimal import Decimal as D

from . import check_direct as check
from . import direct


class Comparison(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = check.orbit.load("direct.json")

    def test_calculations(self):
        a = direct.analyze()
        self.assertEqual(direct.encode(a), direct.OUT.read_bytes())
        check.audit(self.report)
        for name in ("printed", "example", "dr3", "dr4_association"):
            for step in ("1s", "15s"):
                trial = a["comparisons"][name][step]
                self.assertIs(trial["all_display_bins"], name == "example")
                if name.startswith("dr"):
                    self.assertEqual(trial["relative_bins"], [False, True])

    def test_overlapping_bin(self):
        self.assertEqual(direct.status(-0.1, 0.004, 0.5), "inside")
        self.assertEqual(direct.status(0.6, 0.2, 0.5), "overlaps")
        self.assertEqual(direct.status(-1.0, 0.004, 0.5), "outside")
        self.assertEqual(direct.status(1.0, 0.0, 1.0), "overlaps")

    def test_changed_decisions(self):
        for keys, answer in [
            (("confirmed_sites",), 1),
            (("max_direction_rounding_deg",), D(".001")),
            (("comparisons", "dr3", "1s", "all_display_bins"), True),
            (("comparisons", "dr3", "15s", "time_after_printed_s"), D(".103")),
            (("comparisons", "example", "1s", "star_offsets", 1), D("0.30")),
            (
                ("comparisons", "dr4_association", "one_second_bins_at_fixed_star", 0),
                "inside",
            ),
            (("body_apparent", "coordinate_bins", 0), "inside"),
            (
                ("normals_at_printed_stars", "apparent", 1, "possible_printed_angle"),
                True,
            ),
            (("direct_minus_interpolation_mas", 2), D(".03")),
            (("recording_utc", 0), "15:54:44"),
        ]:
            data = deepcopy(self.report)
            cur = data
            for part in keys[:-1]:
                cur = cur[part]
            cur[keys[-1]] = answer
            with self.subTest(field=keys), self.assertRaises(ValueError):
                check.audit(data)

    def test_swapped_catalogues(self):
        data = deepcopy(self.report)
        table = data["comparisons"]
        table["dr3"], table["dr4_association"] = table["dr4_association"], table["dr3"]
        with self.assertRaisesRegex(ValueError, "offsets"):
            check.audit(data)

    def test_insufficient_precision(self):
        _, rows, _ = direct.inputs()
        points = [(x[1], x[2], x[5]) for x in rows]
        points[1] = ("97.46091", *points[1][1:])
        with self.assertRaises(ValueError):
            direct.directions(direct.b.parse(direct.b.ICRF), points)
        with self.assertRaises(ValueError):
            direct.precision(points[1], {"distance_mas": 152})
